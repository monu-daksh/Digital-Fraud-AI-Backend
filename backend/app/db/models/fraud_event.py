"""
ORM Model — Fraud Event
=========================
Stores all scored transactions for RBI audit trail.
TimescaleDB hypertable partitioned by `created_at` (set up in migration).

DPDP Act compliance:
- Phone numbers stored as SHA-256 hashes only
- No names, no bank account numbers, no UPI IDs stored
- Amount stored for RBI reporting — not PII
"""

import json
from datetime import datetime
from typing import List, Optional

from sqlalchemy import Column, DateTime, Float, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB

from app.db.session import Base


class FraudEvent(Base):
    """
    Persisted record of every scored transaction (risk score >= 40).
    Low-risk transactions (< 40) are only counted, not stored individually.
    """

    __tablename__ = "fraud_events"

    # Primary key — auto-incremented for TimescaleDB compatibility
    id = Column(Integer, primary_key=True, index=True)

    # Transaction identifiers
    transaction_ref = Column(String(64), nullable=False, index=True, unique=True)

    # Anonymised parties (SHA-256 hashed — DPDP Act compliant)
    payer_phone_hash = Column(String(64), nullable=False, index=True)
    payee_phone_hash = Column(String(64), nullable=False, index=True)

    # Transaction details
    amount = Column(Float, nullable=False)

    # Fraud scoring output
    risk_score = Column(Integer, nullable=False)
    action = Column(String(16), nullable=False)  # allow / warn / block
    reason_codes = Column(JSONB, default=list)    # ["HIGH_FRI_SCORE", ...]

    # Metadata
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)

    # Audit fields
    reported_to_1930 = Column(Integer, default=0)  # 0=no, 1=yes
    complaint_id = Column(String(64), nullable=True)  # 1930 complaint ref

    def __repr__(self):
        return f"<FraudEvent ref={self.transaction_ref} score={self.risk_score}>"
