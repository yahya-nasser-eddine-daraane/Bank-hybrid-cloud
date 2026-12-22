from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path
import socket

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, verify_password
from app.database import Base, SessionLocal, engine, get_db
from app.logging_config import bank_logger
from app.models import Account, Transaction, User
from app.seed import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure tables exist and seed fictional demo data on startup
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    bank_logger.info("Banking API started", extra={"event": "app_startup"})
    yield


app = FastAPI(
    title="Hybrid-Cloud Demo Banking API",
    description="Academic prototype for virtualization, K3s orchestration, security, and Elastic monitoring.",
    version="1.0.0",
    lifespan=lifespan,
)


# --- Pydantic Schemas ---

class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str


class TransferRequest(BaseModel):
    to_account_number: str = Field(..., examples=["ACC-1002"])
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2, examples=["150.00"])
    description: str = Field(default="Bank transfer", max_length=255)


# --- Endpoints ---

@app.get("/", include_in_schema=False)
def serve_web_app():
    """Serve the interactive banking web application."""
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health", tags=["Infrastructure"])
def health_check(db: Session = Depends(get_db)):
    """Used by Kubernetes liveness/readiness probes to verify app + DB connectivity."""
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as exc:
        bank_logger.error("Database health check failed", extra={"event": "health_check_failed", "reason": str(exc)})
        raise HTTPException(status_code=503, detail="Database unreachable")

    return {
        "status": "ok",
        "database": db_status,
        "pod_hostname": socket.gethostname(),
    }


@app.post("/auth/login", response_model=TokenResponse, tags=["Authentication"])
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == body.username).first()
    if not user or not verify_password(body.password, user.password_hash):
        bank_logger.warning(
            "Failed login attempt",
            extra={"event": "login_failed", "username": body.username, "status": "DENIED"},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    token = create_access_token(user)
    bank_logger.info(
        "User logged in",
        extra={"event": "login_success", "username": user.username, "status": "ALLOWED"},
    )
    return TokenResponse(access_token=token, username=user.username, role=user.role)


@app.get("/accounts/me", tags=["Banking"])
def get_my_accounts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accounts = db.query(Account).filter(Account.owner_id == current_user.id).all()
    bank_logger.info(
        "Account balance consulted",
        extra={"event": "balance_checked", "username": current_user.username},
    )
    return {
        "username": current_user.username,
        "full_name": current_user.full_name,
        "accounts": [
            {
                "account_number": acc.account_number,
                "balance": str(acc.balance),
                "currency": acc.currency,
            }
            for acc in accounts
        ],
    }


@app.post("/transfers", tags=["Banking"])
def create_transfer(
    body: TransferRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    source = db.query(Account).filter(Account.owner_id == current_user.id).first()
    if not source:
        raise HTTPException(status_code=404, detail="No source account found for user")

    target = db.query(Account).filter(Account.account_number == body.to_account_number).first()
    if not target:
        bank_logger.warning(
            "Transfer rejected: target account not found",
            extra={
                "event": "transfer_rejected",
                "username": current_user.username,
                "account_number": source.account_number,
                "to_account": body.to_account_number,
                "amount": float(body.amount),
                "reason": "target_not_found",
            },
        )
        raise HTTPException(status_code=404, detail="Destination account not found")

    if source.id == target.id:
        raise HTTPException(status_code=400, detail="Cannot transfer to the same account")

    if source.balance < body.amount:
        bank_logger.warning(
            "Transfer rejected: insufficient funds",
            extra={
                "event": "transfer_rejected",
                "username": current_user.username,
                "account_number": source.account_number,
                "to_account": target.account_number,
                "amount": float(body.amount),
                "reason": "insufficient_funds",
            },
        )
        raise HTTPException(status_code=400, detail="Insufficient funds")

    # Atomic debit + credit + audit record
    source.balance -= body.amount
    target.balance += body.amount
    tx = Transaction(
        from_account_id=source.id,
        to_account_id=target.id,
        amount=body.amount,
        description=body.description,
        status="COMPLETED",
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)

    # Flag large transfers (>= 1000 EUR) in logs for Elastic Stack suspicious-activity monitoring
    event_name = "high_value_transfer" if body.amount >= Decimal("1000.00") else "transfer_completed"
    bank_logger.info(
        "Transfer completed",
        extra={
            "event": event_name,
            "username": current_user.username,
            "account_number": source.account_number,
            "to_account": target.account_number,
            "amount": float(body.amount),
            "status": "COMPLETED",
        },
    )

    return {
        "transaction_id": tx.id,
        "from_account": source.account_number,
        "to_account": target.account_number,
        "amount": str(tx.amount),
        "new_balance": str(source.balance),
        "status": tx.status,
    }


@app.get("/transactions", tags=["Banking"])
def get_transaction_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_account_ids = [
        acc.id for acc in db.query(Account.id).filter(Account.owner_id == current_user.id).all()
    ]
    if not user_account_ids:
        return {"transactions": []}

    txs = (
        db.query(Transaction)
        .filter(
            (Transaction.from_account_id.in_(user_account_ids))
            | (Transaction.to_account_id.in_(user_account_ids))
        )
        .order_by(Transaction.created_at.desc())
        .all()
    )

    account_map = {acc.id: acc.account_number for acc in db.query(Account).all()}

    return {
        "username": current_user.username,
        "transactions": [
            {
                "id": tx.id,
                "from_account": account_map.get(tx.from_account_id, "SYSTEM_DEPOSIT"),
                "to_account": account_map.get(tx.to_account_id),
                "amount": str(tx.amount),
                "description": tx.description,
                "status": tx.status,
                "created_at": tx.created_at.isoformat(),
            }
            for tx in txs
        ],
    }
