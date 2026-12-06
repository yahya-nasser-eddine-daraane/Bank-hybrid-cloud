import json
import logging
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON for Filebeat / Elastic Stack ingestion."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": "banking-api",
            "message": record.getMessage(),
        }
        # Include any structured fields passed via extra={"event": ..., ...}
        for key in ("event", "username", "account_number", "to_account", "amount", "status", "reason"):
            if hasattr(record, key):
                log_entry[key] = getattr(record, key)
        return json.dumps(log_entry)


def setup_logger() -> logging.Logger:
    logger = logging.getLogger("banking")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.propagate = False
    return logger


bank_logger = setup_logger()
