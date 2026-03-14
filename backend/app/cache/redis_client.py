"""
Redis Caching Client
======================
Sub-millisecond caching for:
  - DoT FRI phone risk scores (TTL: 5 minutes)
  - Known fraud phone numbers (TTL: 24 hours)
  - Rate limiting per API key (future)

Why Redis: UPI transactions require < 200ms total latency.
DoT FRI API takes ~80ms. Caching saves 79ms on repeat lookups.
"""

import json
from typing import Any, Optional

import redis.asyncio as aioredis

from app.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


class RedisClient:
    """
    Async Redis client wrapper with typed get/set methods.
    Handles connection lifecycle and serialization.
    """

    def __init__(self):
        self.client: Optional[aioredis.Redis] = None

    async def connect(self):
        """Create async Redis connection pool."""
        self.client = aioredis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD or None,
            db=settings.REDIS_DB,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=5,
        )
        # Verify connection
        await self.client.ping()
        logger.info("Redis connection established")

    async def disconnect(self):
        """Close Redis connection pool gracefully."""
        if self.client:
            await self.client.aclose()

    async def get(self, key: str) -> Optional[Any]:
        """Get a value from cache. Returns None if key not found."""
        try:
            value = await self.client.get(key)
            return json.loads(value) if value else None
        except Exception as e:
            logger.warning("Redis get failed", key=key, error=str(e))
            return None

    async def set(self, key: str, value: Any, ttl: int = settings.REDIS_TTL_SECONDS):
        """Set a value in cache with TTL (seconds)."""
        try:
            await self.client.setex(key, ttl, json.dumps(value))
        except Exception as e:
            logger.warning("Redis set failed", key=key, error=str(e))

    async def delete(self, key: str):
        """Delete a cache key (e.g. when a phone is confirmed fraudulent)."""
        try:
            await self.client.delete(key)
        except Exception as e:
            logger.warning("Redis delete failed", key=key, error=str(e))

    # --- Typed helpers for specific use cases ---

    async def get_fri_score(self, phone: str) -> Optional[int]:
        """Get cached DoT FRI score for a phone number."""
        cached = await self.get(f"fri:{phone}")
        return int(cached) if cached is not None else None

    async def set_fri_score(self, phone: str, score: int):
        """Cache DoT FRI score for a phone number (5-minute TTL)."""
        await self.set(f"fri:{phone}", score, ttl=settings.REDIS_TTL_SECONDS)

    async def mark_phone_fraudulent(self, phone: str, hours: int = 24):
        """Mark a phone number as confirmed fraudulent (24-hour TTL)."""
        await self.set(f"fraud_phone:{phone}", 1, ttl=hours * 3600)

    async def is_phone_fraudulent(self, phone: str) -> bool:
        """Check if phone is in the confirmed fraud blacklist."""
        result = await self.get(f"fraud_phone:{phone}")
        return result is not None


# Singleton instance — import this everywhere
redis_client = RedisClient()
