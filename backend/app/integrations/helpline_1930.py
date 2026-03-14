"""
1930 National Cybercrime Helpline Integration
==============================================
Auto-files fraud complaints with India's cybercrime helpline via webhook.

The 1930 helpline is operated by I4C (Indian Cyber Crime Coordination Centre)
under MHA. Banks and fintechs can integrate via the NCRP webhook API.

Reference: https://cybercrime.gov.in/

Note: This integration requires a formal agreement with I4C/MHA.
Apply via: https://cybercrime.gov.in/Webform/legalagency.aspx
"""

import uuid
from typing import Optional

import httpx

from app.config import settings
from app.schemas.report import ReportRequest
from app.utils.logger import get_logger

logger = get_logger(__name__)


class Helpline1930Client:
    """
    Client for filing automated fraud complaints with the 1930 helpline.
    """

    async def file_complaint(self, report: ReportRequest) -> Optional[str]:
        """
        Files a fraud complaint with the 1930 NCRP system.

        Args:
            report: Fraud report payload

        Returns:
            Complaint ID from 1930 system, or a local fallback ID.
        """
        if not settings.HELPLINE_1930_WEBHOOK_URL:
            # Dev mode: simulate complaint filing
            complaint_id = f"DEV-{uuid.uuid4().hex[:8].upper()}"
            logger.info(
                "1930 webhook not configured — simulated complaint",
                complaint_id=complaint_id,
            )
            return complaint_id

        payload = {
            "transaction_ref": report.transaction_ref,
            "fraud_type": report.fraud_type,
            "amount": report.amount,
            "description": report.description or "",
            "bank_name": report.bank_name or "",
            # Victim phone is sent in E.164 format — 1930 system will contact them
            "victim_phone": f"+91{report.victim_phone}",
            "source": "digital-fraud-ai-shield",
            "source_version": "1.0",
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    settings.HELPLINE_1930_WEBHOOK_URL,
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {settings.HELPLINE_1930_API_KEY}",
                        "Content-Type": "application/json",
                    },
                )
                response.raise_for_status()
                data = response.json()
                complaint_id = data.get("complaint_id", uuid.uuid4().hex)
                logger.info("Complaint filed with 1930", complaint_id=complaint_id)
                return complaint_id

        except Exception as e:
            logger.error("Failed to file 1930 complaint", error=str(e))
            # Return a local ID so we can retry later
            return f"PENDING-{uuid.uuid4().hex[:8].upper()}"
