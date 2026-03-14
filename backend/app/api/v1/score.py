"""
UPI Transaction Scoring Endpoint
==================================
POST /api/v1/score

Core endpoint: scores a UPI transaction in real time.
Runs 3 parallel checks:
  1. DoT FRI phone risk score (external API)
  2. XGBoost transaction anomaly score (local ML)
  3. Mule account check (GNN — future)

Target latency: < 200ms (RBI compliance SLA)

Compliance:
- Input phone numbers are hashed before logging (DPDP Act 2023)
- All fraud events persisted to TimescaleDB for RBI audit trail
"""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.risk_engine import RiskEngine
from app.dependencies import get_db, get_redis, verify_api_key
from app.integrations.dot_fri import DotFriClient
from app.schemas.score import ScoreRequest, ScoreResponse
from app.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post(
    "/",
    response_model=ScoreResponse,
    summary="Score a UPI transaction for fraud risk",
    description=(
        "Accepts a UPI transaction payload and returns a risk score (0-100) "
        "with reason codes. Score < 40 = allow, 40-70 = warn, > 70 = block. "
        "Compliant with RBI Financial Risk Indicator mandate."
    ),
)
async def score_transaction(
    payload: ScoreRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[object, Depends(get_redis)],
    _: Annotated[str, Depends(verify_api_key)],
):
    """
    Main transaction scoring handler.

    Flow:
    1. Check Redis cache for known risky payee (< 1ms)
    2. Run ML anomaly score + DoT FRI in parallel (< 150ms)
    3. Aggregate into final risk score via RiskEngine
    4. Persist fraud event to DB if score > threshold
    5. Return score + reason codes + recommended action
    """
    scorer = request.app.state.transaction_scorer
    dot_fri = DotFriClient()

    # Run ML scoring and DoT FRI lookup in parallel for speed
    ml_score_task = asyncio.create_task(
        scorer.score_async(payload)
    )
    fri_score_task = asyncio.create_task(
        dot_fri.get_risk_score(payload.payee_phone, redis)
    )

    ml_result, fri_score = await asyncio.gather(ml_score_task, fri_score_task)

    # Aggregate all signals into final risk score
    engine = RiskEngine()
    response = engine.aggregate(
        transaction=payload,
        ml_score=ml_result,
        fri_score=fri_score,
    )

    # Persist high-risk events to audit trail (async, non-blocking)
    if response.risk_score >= 40:
        asyncio.create_task(
            _persist_fraud_event(db, payload, response)
        )

    logger.info(
        "Transaction scored",
        score=response.risk_score,
        action=response.action,
        # NOTE: Phone number is hashed in logger middleware (DPDP Act)
    )

    return response


async def _persist_fraud_event(db: AsyncSession, payload: ScoreRequest, response: ScoreResponse):
    """
    Persist fraud event to TimescaleDB for RBI audit trail.
    Only stores anonymised data — no raw PII (DPDP Act 2023).
    """
    from app.db.models.fraud_event import FraudEvent
    from app.utils.anonymizer import hash_phone

    event = FraudEvent(
        transaction_ref=payload.transaction_ref,
        payee_phone_hash=hash_phone(payload.payee_phone),
        payer_phone_hash=hash_phone(payload.payer_phone),
        amount=payload.amount,
        risk_score=response.risk_score,
        action=response.action,
        reason_codes=response.reason_codes,
    )
    db.add(event)
    await db.commit()
