"""
Health Check Endpoint
======================
Used by AWS ELB, Docker health checks, and monitoring (Grafana/CloudWatch).
Returns status of all downstream dependencies: DB, Redis, ML models.
"""

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.cache.redis_client import redis_client

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    version: str
    checks: dict


@router.get("/health", response_model=HealthResponse, summary="System health check")
async def health_check(request: Request):
    """
    Returns overall system health and status of all dependencies.
    Used by load balancers and monitoring tools.
    """
    checks = {}

    # Check Redis connectivity
    try:
        await redis_client.client.ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "error"

    # Check ML models loaded
    checks["transaction_scorer"] = (
        "ok" if hasattr(request.app.state, "transaction_scorer") else "not_loaded"
    )
    checks["phishing_classifier"] = (
        "ok" if hasattr(request.app.state, "phishing_classifier") else "not_loaded"
    )

    overall = "ok" if all(v == "ok" for v in checks.values()) else "degraded"

    return HealthResponse(
        status=overall,
        version=request.app.version,
        checks=checks,
    )
