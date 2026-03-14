"""
Twilio SMS Alert Integration
==============================
Sends fraud alert SMS to victims via Twilio India routes.

Cost: ~Rs.0.15/SMS via Twilio India (much cheaper than direct SMPP at scale).
For > 10M SMS/month, consider switching to Route Mobile or Kaleyra (India-native).

SMS templates must be pre-approved by TRAI (DLT registration mandatory for India).
DLT registration: https://www.trai.gov.in/
"""

from app.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

# TRAI DLT-approved SMS template (must match exactly for delivery)
FRAUD_ALERT_TEMPLATE = (
    "ALERT: A suspicious UPI transaction of Rs.{amount} (Ref: {ref}) "
    "has been flagged. If not authorised by you, call 1930 immediately. "
    "-FraudShield"
)


class TwilioSMSClient:
    """
    Sends SMS alerts to fraud victims via Twilio.
    """

    def __init__(self):
        self.client = None
        self._init_client()

    def _init_client(self):
        """Initialise Twilio client. Skips if credentials not configured."""
        if settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN:
            try:
                from twilio.rest import Client
                self.client = Client(
                    settings.TWILIO_ACCOUNT_SID,
                    settings.TWILIO_AUTH_TOKEN,
                )
                logger.info("Twilio client initialised")
            except ImportError:
                logger.warning("twilio package not installed — SMS alerts disabled")
        else:
            logger.warning("Twilio credentials not configured — SMS alerts disabled")

    async def send_fraud_alert(
        self,
        to_number: str,
        transaction_ref: str,
        amount: float,
    ) -> bool:
        """
        Sends fraud alert SMS to the victim.

        Args:
            to_number: Victim's 10-digit Indian mobile number
            transaction_ref: Transaction reference for tracking
            amount: Fraudulent amount in INR

        Returns:
            True if sent successfully, False otherwise.
        """
        if not self.client:
            logger.info(
                "SMS alert skipped (Twilio not configured)",
                to_suffix=to_number[-4:],
            )
            return False

        message_body = FRAUD_ALERT_TEMPLATE.format(
            amount=f"{amount:,.0f}",
            ref=transaction_ref[:12],  # Truncate for SMS length
        )

        try:
            message = self.client.messages.create(
                body=message_body,
                from_=settings.TWILIO_FROM_NUMBER,
                to=f"+91{to_number}",
            )
            logger.info("Fraud alert SMS sent", sid=message.sid, to_suffix=to_number[-4:])
            return True
        except Exception as e:
            logger.error("Failed to send SMS alert", error=str(e), to_suffix=to_number[-4:])
            return False
