import json
import logging
import os
import sys
from datetime import datetime, timezone

_REDACTED = "[redacted]"
_SECRET_VARS = ("DATABASE_URL", "ADMIN_API_KEY")
_KNOWN_SECRETS = (
    "postgresql://postgres:postgres@localhost:5432/cantina",
    "dev-admin-key",
)
_RESERVED = {
    "name",
    "msg",
    "args",
    "levelname",
    "levelno",
    "pathname",
    "filename",
    "module",
    "exc_info",
    "exc_text",
    "stack_info",
    "lineno",
    "funcName",
    "created",
    "msecs",
    "relativeCreated",
    "thread",
    "threadName",
    "processName",
    "process",
    "message",
    "taskName",
    "event",
}
_BLOCKED = {"admin_api_key", "database_url", "ADMIN_API_KEY", "DATABASE_URL"}


def redact(text: str) -> str:
    cleaned = text
    for name in _SECRET_VARS:
        value = os.getenv(name)
        if value:
            cleaned = cleaned.replace(value, _REDACTED)
    for secret in _KNOWN_SECRETS:
        cleaned = cleaned.replace(secret, _REDACTED)
    return cleaned


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "message": redact(record.getMessage()),
            "event": getattr(record, "event", "app"),
        }
        for key, value in record.__dict__.items():
            if key in _RESERVED or key in _BLOCKED or key.startswith("_"):
                continue
            if isinstance(value, str):
                payload[key] = redact(value)
            else:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = redact(self.formatException(record.exc_info))
        return json.dumps(payload, default=str, ensure_ascii=False)


def setup_logging() -> None:
    root = logging.getLogger()
    if any(isinstance(handler.formatter, JsonFormatter) for handler in root.handlers):
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
