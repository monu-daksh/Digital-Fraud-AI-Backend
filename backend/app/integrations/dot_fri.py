"""
DoT Financial Risk Indicator (FRI) Integration
================================================
Fetches the Government of India's FRI risk score for a phone number.

The FRI is a 0-100 risk score assigned by the Department of Telecommunications
based on call patterns, SIM swap history, and fraud complaint history.

RBI mandates all banks integrate FRI into their fraud detection pipeline.
Reference: https://sancharsaathi.gov.in/

Caching: FRI scores cached in Redis for 5 minutes (TTL configured in settings).
If DoT API is unavailable, returns None and logs a warning — scoring proceeds
without FRI signal (weight redistributed to ML model).
"""

import httpx
from typing import Optional

from app.cache.redis_client import RedisClient
from app.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

# Request timeout — must leave room for ML scoring within 200ms SLA
DOT_API_TIMEOUT_SECONDS = 0.5


class DotFriClient:
    """
    Async client for DoT Financial Risk Indicator API.
    Returns a 0-100 risk score for a given Indian mobile number.
    """

    async def get_risk_score(
        self,
        phone: str,
        redis: Optional[RedisClient] = None,
    ) -> Optional[int]:
        """
        Fetch FRI risk score for a phone number.

        Priority:
        1. Redis cache (< 1ms)
        2. DoT API (target < 80ms)
        3. None (API unavailable — fallback scoring)

        Args:
            phone: 10-digit Indian mobile number
            redis: Redis client for caching

        Returns:
            FRI score 0-100, or None if unavailable
        """
        # Check Redis cache first
        if redis:
            cached_score = await redis.get_fri_score(phone)
            if cached_score is not None:
                logger.debug("FRI score cache hit", phone_suffix=phone[-4:])
                return cached_score

        # Call DoT API
        score = await self._call_dot_api(phone)

        # Cache the result (even None is useful to know we tried)
        if redis and score is not None:
            await redis.set_fri_score(phone, score)

        return score

    async def _call_dot_api(self, phone: str) -> Optional[int]:
        """
        Make authenticated request to DoT FRI API.
        Returns score 0-100 or None on failure.
        """
        if not settings.DOT_FRI_API_KEY:
            # API key not configured — skip silently in dev
            logger.debug("DoT FRI API key not configured — skipping")
            return None

        try:
            async with httpx.AsyncClient(timeout=DOT_API_TIMEOUT_SECONDS) as client:
                response = await client.get(
                    f"{settings.DOT_FRI_API_URL}/score",
                    params={"phone": phone},
                    headers={
                        "Authorization": f"Bearer {settings.DOT_FRI_API_KEY}",
                        "X-Source": "digital-fraud-ai-shield",
                    },
                )
                response.raise_for_status()
                data = response.json()

                score = data.get("fri_score")
                if score is not None:
                    logger.debug("FRI score fetched", phone_suffix=phone[-4:], score=score)
                    return int(score)

        except httpx.TimeoutException:
            logger.warning("DoT FRI API timeout — proceeding without FRI signal")
        except httpx.HTTPStatusError as e:
            logger.warning("DoT FRI API error", status=e.response.status_code)
        except Exception as e:
            logger.error("DoT FRI API unexpected error", error=str(e))

        return None
