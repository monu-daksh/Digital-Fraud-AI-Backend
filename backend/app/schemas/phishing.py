"""
Pydantic Schemas — Phishing Detection
"""

from typing import List, Optional
from enum import Enum
from pydantic import BaseModel, Field, HttpUrl


class PhishingLabel(str, Enum):
    PHISHING = "phishing"
    LEGITIMATE = "legitimate"
    SUSPICIOUS = "suspicious"


class SMSRequest(BaseModel):
    """Incoming SMS classification request."""
    text: str = Field(..., min_length=5, max_length=1600, description="SMS message text (Hindi or English)")
    sender: Optional[str] = Field(None, description="Sender number or alphanumeric ID (e.g. VM-HDFCBK)")


class SMSResponse(BaseModel):
    """SMS phishing classification result."""
    label: PhishingLabel
    confidence: float = Field(..., ge=0.0, le=1.0)
    detected_patterns: List[str] = Field(default=[], description="e.g. ['OTP_SOLICITATION', 'URGENCY_LANGUAGE', 'FAKE_BANK_NAME']")
    recommended_action: str


class URLRequest(BaseModel):
    """URL to check for phishing."""
    url: str = Field(..., description="URL to classify (http or https)")


class URLResponse(BaseModel):
    """URL phishing classification result."""
    url: str
    label: PhishingLabel
    confidence: float = Field(..., ge=0.0, le=1.0)
    risk_indicators: List[str] = Field(default=[], description="e.g. ['LOOKALIKE_DOMAIN', 'NEWLY_REGISTERED', 'MISSING_HTTPS']")
    safe_to_visit: bool
