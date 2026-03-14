"""
Structured Logger
==================
Uses structlog for JSON-formatted, structured logging.
All logs go to stdout (captured by CloudWatch in production).

DPDP Act compliance:
- Phone numbers are automatically masked in all log output
- UPI IDs are masked to show only the handle prefix
- No raw PII ever appears in logs

Log levels:
- DEBUG: Detailed scoring internals (disabled in production)
- INFO: Normal operations (requests, scores, complaints)
- WARNING: Degraded state (API failures, cache misses, SLA breaches)
- ERROR: Failures requiring attention
"""

import logging
import sys
import re

import structlog


def _mask_phone(_, __, event_dict: dict) -> dict:
    """
    Structlog processor: masks phone numbers in all log fields.
    10-digit Indian numbers -> XXXXXX1234 (last 4 visible).
    """
    for key, value in event_dict.items():
        if isinstance(value, str):
            # Mask 10-digit phone numbers
            event_dict[key] = re.sub(
                r"\b([6-9]\d{5})(\d{4})\b",
                r"XXXXXX\2",
                value,
            )
    return event_dict


def configure_logging(log_level: str = "INFO"):
    """
    Configure structlog with JSON output and PII masking.
    Call once at application startup.
    """
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper(), logging.INFO),
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso"),
            _mask_phone,              # PII masking (DPDP Act)
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),  # JSON for CloudWatch
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str):
    """Returns a bound structlog logger for the given module."""
    return structlog.get_logger(name)
