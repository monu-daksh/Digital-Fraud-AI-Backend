"""
PII Anonymization Utilities
=============================
DPDP Act 2023 compliance layer.
All personal data must be anonymised before storage or logging.

Functions:
- hash_phone: SHA-256 hash of phone number (one-way, collision-resistant)
- hash_upi_id: SHA-256 hash of UPI ID
- mask_phone: Mask for display (XXXXXX1234)

We use SHA-256 with a server-side salt (SECRET_KEY) to prevent
rainbow table attacks on the hashed phone numbers.
"""

import hashlib
import hmac

from app.config import settings


def _hmac_hash(value: str) -> str:
    """
    HMAC-SHA256 hash with server secret key.
    Consistent across calls (same input = same hash) but not reversible.
    Used for storing anonymised identifiers in the audit trail.
    """
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        value.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def hash_phone(phone: str) -> str:
    """
    One-way hash of a phone number for storage.
    DPDP Act compliant — cannot be reversed to original number.

    Args:
        phone: 10-digit Indian mobile number

    Returns:
        64-character hex string (SHA-256 HMAC)
    """
    return _hmac_hash(f"phone:{phone}")


def hash_upi_id(upi_id: str) -> str:
    """
    One-way hash of a UPI ID for storage.

    Args:
        upi_id: UPI ID in handle@bank format

    Returns:
        64-character hex string (SHA-256 HMAC)
    """
    return _hmac_hash(f"upi:{upi_id.lower()}")


def mask_phone(phone: str) -> str:
    """
    Mask phone number for display in dashboards/logs.
    Shows only last 4 digits.

    Example: "9876543210" -> "XXXXXX3210"
    """
    if len(phone) >= 4:
        return "X" * (len(phone) - 4) + phone[-4:]
    return "XXXX"


def mask_upi_id(upi_id: str) -> str:
    """
    Mask UPI ID for display.
    Shows only the handle prefix and bank suffix.

    Example: "ravi.kumar@paytm" -> "ravi.****@paytm"
    """
    if "@" in upi_id:
        handle, bank = upi_id.split("@", 1)
        masked_handle = handle[:4] + "****" if len(handle) > 4 else "****"
        return f"{masked_handle}@{bank}"
    return "****"
