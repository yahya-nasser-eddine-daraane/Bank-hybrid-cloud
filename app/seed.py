from decimal import Decimal
from sqlalchemy.orm import Session

from app.auth import hash_password
from app.models import Account, Transaction, User


def seed_demo_data(db: Session) -> None:
    """Populate fictional users, accounts, and sample transactions if the DB is empty."""
    if db.query(User).first() is not None:
        return

    alice = User(
        username="alice",
        full_name="Alice Martin (Fictional)",
        password_hash=hash_password("alice123"),
        role="customer",
    )
    bob = User(
        username="bob",
        full_name="Bob Dupont (Fictional)",
        password_hash=hash_password("bob123"),
        role="customer",
    )
    charlie = User(
        username="charlie",
        full_name="Charlie Benali (Fictional)",
        password_hash=hash_password("charlie123"),
        role="customer",
    )
    admin = User(
        username="bankadmin",
        full_name="Bank Security Admin (Fictional)",
        password_hash=hash_password("admin123"),
        role="admin",
    )

    db.add_all([alice, bob, charlie, admin])
    db.flush()

    acc_alice = Account(account_number="ACC-1001", owner_id=alice.id, balance=Decimal("2500.00"), currency="EUR")
    acc_bob = Account(account_number="ACC-1002", owner_id=bob.id, balance=Decimal("1200.00"), currency="EUR")
    acc_charlie = Account(account_number="ACC-1003", owner_id=charlie.id, balance=Decimal("4800.00"), currency="EUR")

    db.add_all([acc_alice, acc_bob, acc_charlie])
    db.flush()

    tx1 = Transaction(
        from_account_id=None,
        to_account_id=acc_alice.id,
        amount=Decimal("2500.00"),
        description="Initial fictional opening deposit",
        status="COMPLETED",
    )
    tx2 = Transaction(
        from_account_id=acc_charlie.id,
        to_account_id=acc_bob.id,
        amount=Decimal("200.00"),
        description="Fictional rent split",
        status="COMPLETED",
    )
    db.add_all([tx1, tx2])
    db.commit()
