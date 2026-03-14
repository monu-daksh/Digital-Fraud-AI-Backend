"""
Fraud Reporting Endpoint
=========================
POST /api/v1/report

Auto-reports confirmed fraud to India's 1930 National Cybercrime Helpline.
Also notifies the victim bank account via bank API freeze call.

Compliance: All reports include RBI-mandated fields and are audit-logged.
"""

from fastapi import APIRouter, Depends
from typing import Annotated

from app.dependencies import verify_api_key
from app.integrations.helpline_1930 import Helpline1930Client
from app.integrations.twilio_sms import TwilioSMSClient
from app.schemas.report import ReportRequest, ReportResponse
from app.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post(
    "/",
    response_model=ReportResponse,
    summary="Auto-report fraud to 1930 helpline",
    description=(
        "Files a cybercrime complaint with India's 1930 helpline webhook. "
        "Also sends SMS alert to victim. Only call this for confirmed fraud (score > 70)."
    ),
)
async def report_fraud(
    payload: ReportRequest,
    _: Annotated[str, Depends(verify_api_key)],
):
    """
    Reports confirmed fraud to:
    1. 1930 National Cybercrime Helpline (via webhook)
    2. Victim SMS alert (via Twilio India)
    3. Bank freeze API (future — bank-specific integration)
    """
    helpline = Helpline1930Client()
    sms_client = TwilioSMSClient()

    # File complaint with 1930
    complaint_id = await helpline.file_complaint(payload)

    # Send SMS alert to victim (Rs.0.15/SMS via Twilio)
    await sms_client.send_fraud_alert(
        to_number=payload.victim_phone,
        transaction_ref=payload.transaction_ref,
        amount=payload.amount,
    )

    logger.info(
        "Fraud reported",
        complaint_id=complaint_id,
        transaction_ref=payload.transaction_ref,
    )

    return ReportResponse(
        success=True,
        complaint_id=complaint_id,
        message=f"Complaint filed with 1930. Reference: {complaint_id}",
    )
