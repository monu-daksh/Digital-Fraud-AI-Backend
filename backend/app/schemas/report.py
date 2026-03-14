"""
Pydantic Schemas — Fraud Reporting
"""

from pydantic import BaseModel, Field
from typing import Optional


class ReportRequest(BaseModel):
    """Fraud report payload to file with 1930 helpline."""
    transaction_ref: str = Field(..., description="Transaction reference to report")
    victim_phone: str = Field(..., description="Victim's phone number for SMS alert")
    amount: float = Field(..., gt=0, description="Fraudulent amount in INR")
    fraud_type: str = Field(..., description="e.g. UPI_FRAUD, PHISHING, DIGITAL_ARREST")
    description: Optional[str] = Field(None, max_length=500)
    bank_name: Optional[str] = Field(None, description="Victim's bank name")


class ReportResponse(BaseModel):
    """Complaint filing response."""
    success: bool
    complaint_id: Optional[str] = None
    message: str
