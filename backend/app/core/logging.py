"""Secure logging configuration avoiding sensitive payloads and credentials."""

from __future__ import annotations

import logging
import re

_SENSITIVE_PATTERN = re.compile(
    r"(bearer\s+[A-Za-z0-9\-_\.]+|password\s*[:=]\s*\S+|secret_key\s*[:=]\s*\S+|api_key\s*[:=]\s*\S+)",
    re.IGNORECASE,
)


class RedactingFilter(logging.Filter):
    """Redact potential bearer tokens or credentials from log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _SENSITIVE_PATTERN.sub("[REDACTED]", record.msg)
        if record.args:
            redacted_args = tuple(
                _SENSITIVE_PATTERN.sub("[REDACTED]", arg) if isinstance(arg, str) else arg
                for arg in (record.args if isinstance(record.args, tuple) else (record.args,))
            )
            record.args = redacted_args
        return True


def configure_logging(level_name: str = "INFO") -> None:
    """Configure application logging with secret redaction."""
    level = getattr(logging, level_name.upper(), logging.INFO)
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=level,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        )
    else:
        root_logger.setLevel(level)

    redactor = RedactingFilter()
    for handler in root_logger.handlers:
        if not any(isinstance(f, RedactingFilter) for f in handler.filters):
            handler.addFilter(redactor)
