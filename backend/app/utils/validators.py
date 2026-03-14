"""
Input Validation Utilities
============================
Validators for India-specific identifiers.
These are used in Pydantic schemas and can also be called directly.
"""

import re


def is_valid_indian_phone(phone: str) -> bool:
    """
    Validates a 10-digit Indian mobile number.
    Must start with 6, 7, 8, or 9 (TRAI-assigned ranges).
    """
    return bool(re.match(r"^[6-9]\d{9}$", phone))


def is_valid_upi_id(upi_id: str) -> bool:
    """
    Validates UPI ID format (handle@bank).
    Handles: alphanumeric, dots, hyphens in handle.
    """
    return bool(re.match(r"^[\w.\-]{3,}@[\w]{3,}$", upi_id))


def is_valid_ifsc(ifsc: str) -> bool:
    """
    Validates Indian IFSC code format.
    Format: 4-letter bank code + 0 + 6-char branch code.
    Example: HDFC0001234
    """
    return bool(re.match(r"^[A-Z]{4}0[A-Z0-9]{6}$", ifsc))


def is_valid_pan(pan: str) -> bool:
    """
    Validates PAN card number format.
    Format: 5 letters + 4 digits + 1 letter.
    Example: ABCDE1234F
    Note: Only validates format, not actual PAN validity.
    """
    return bool(re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]$", pan))
