"""
FastAPI Shared Dependencies
============================
Dependency injection functions used across all API routes.
Provides: DB session, Redis client, API key auth, ML model instances.
"""

from typing import AsyncGenerator

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.cache.redis_client import redis_client
from app.config import settings
from app.db.session import AsyncSessionLocal
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# API Key Authentication
# ---------------------------------------------------------------------------
api_key_scheme = APIKeyHeader(name=settings.API_KEY_HEADER, auto_error=False)


async def verify_api_key(api_key: str = Security(api_key_scheme)) -> str:
    """
    Validates the API key sent in X-API-Key header.
    All bank integrations must send a valid API key.
    Raises 401 if key is missing or invalid.
    """
    if not api_key or api_key not in settings.API_KEYS:
        logger.warning("Invalid or missing API key attempt")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key. Contact support@fraudshield.in",
        )
    return api_key


# ---------------------------------------------------------------------------
# Database Session
# ---------------------------------------------------------------------------
async def get_db() -> AsyncGenerator:
    """
    Provides an async SQLAlchemy database session per request.
    Session is automatically committed on success, rolled back on error.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ---------------------------------------------------------------------------
# Redis Client
# ---------------------------------------------------------------------------
async def get_redis():
    """Provides the Redis client for caching operations."""
    return redis_client


# ---------------------------------------------------------------------------
# ML Model instances (loaded at startup, injected per-request)
# ---------------------------------------------------------------------------
async def get_transaction_scorer(request):
    """Returns the pre-loaded XGBoost transaction scorer."""
    return request.app.state.transaction_scorer


async def get_phishing_classifier(request):
    """Returns the pre-loaded IndicBERT phishing classifier."""
    return request.app.state.phishing_classifier
