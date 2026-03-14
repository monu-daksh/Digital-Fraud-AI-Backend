"""
Pydantic Schemas — Transaction Scoring
========================================
Request and response models for POST /api/v1/score.
All fields validated strictly to prevent injection attacks.
"""

from datetime import datetime
from typing import List, Optional
from enum import Enum

from pydantic import BaseModel, Field, field_validator
import re


class TransactionType(str, Enum):
    """UPI transaction type classification."""
    P2P = "p2p"          # Person to person
    P2M = "p2m"          # Person to merchant
    COLLECT = "collect"   # Collect request (higher fraud risk)
    REFUND = "refund"


class RiskAction(str, Enum):
    """Recommended action based on risk score."""
    ALLOW = "allow"      # Score < 40 — proceed normally
    WARN = "warn"        # Score 40-70 — show warning to user
    BLOCK = "block"      # Score > 70 — block + alert


class ScoreRequest(BaseModel):
    """
    UPI transaction payload sent by the bank/payment app.
    Maps to NPCI UPI transaction fields.
    """

    # Transaction identifiers
    transaction_ref: str = Field(
        ...,
        min_length=8,
        max_length=64,
        description="Unique transaction reference ID (NPCI format)",
        example="TXN2024031412345678",
    )

    # Parties
    payer_upi_id: str = Field(
        ...,
        description="Sender UPI ID (e.g. user@paytm)",
        example="ravi.kumar@paytm",
    )
    payee_upi_id: str = Field(
        ...,
        description="Receiver UPI ID",
        example="merchant@ybl",
    )
    payer_phone: str = Field(
        ...,
        description="Sender phone number (India, 10-digit)",
        example="9876543210",
    )
    payee_phone: str = Field(
        ...,
        description="Receiver phone number (India, 10-digit)",
        example="9123456789",
    )

    # Transaction details
    amount: float = Field(
        ...,
        gt=0,
        le=200000,  # RBI UPI limit Rs.2L per transaction
        description="Transaction amount in INR",
        example=5000.0,
    )
    transaction_type: TransactionType = Field(
        default=TransactionType.P2P,
        description="Type of UPI transaction",
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Transaction initiation time (UTC)",
    )

    # Contextual signals (optional — enriches ML scoring)
    device_fingerprint: Optional[str] = Field(
        None,
        description="Hashed device fingerprint for behavioural biometrics",
    )
    ip_address: Optional[str] = Field(
        None,
        description="Initiating device IP (used for geolocation anomaly)",
    )
    is_new_payee: Optional[bool] = Field(
        None,
        description="True if payer has never paid this payee before",
    )

    @field_validator("payer_phone", "payee_phone")
    @classmethod
    def validate_indian_phone(cls, v: str) -> str:
        """Validates 10-digit Indian mobile number format."""
        if not re.match(r"^[6-9]\d{9}$", v):
            raise ValueError("Must be a valid 10-digit Indian mobile number (starts with 6-9)")
        return v

    @field_validator("payer_upi_id", "payee_upi_id")
    @classmethod
    def validate_upi_id(cls, v: str) -> str:
        """Validates UPI ID format (handle@bank)."""
        if not re.match(r"^[\w.\-]{3,}@[\w]{3,}$", v):
            raise ValueError("Invalid UPI ID format (expected handle@bank)")
        return v.lower()


class ScoreResponse(BaseModel):
    """
    Risk score response returned to the bank/app.
    Includes score, recommended action, and reason codes for transparency.
    """

    transaction_ref: str = Field(..., description="Echo of input transaction reference")

    risk_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Fraud risk score 0-100 (higher = riskier)",
        example=73,
    )

    action: RiskAction = Field(
        ...,
        description="Recommended action: allow / warn / block",
        example="block",
    )

    reason_codes: List[str] = Field(
        default=[],
        description="Human-readable reason codes explaining the score",
        example=["HIGH_FRI_SCORE", "NEW_PAYEE_LARGE_AMOUNT", "UNUSUAL_HOUR"],
    )

    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Model confidence (0-1)",
        example=0.91,
    )

    fri_score: Optional[int] = Field(
        None,
        description="DoT Financial Risk Indicator score for payee phone",
    )

    processing_time_ms: Optional[float] = Field(
        None,
        description="Server-side processing time in milliseconds",
    )
