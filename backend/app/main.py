"""
Digital Fraud AI Shield — FastAPI Application Entry Point
=========================================================
Main application factory. Registers all routers, middleware,
startup/shutdown events, and global exception handlers.

Compliance notes:
- All endpoints log to TimescaleDB for RBI audit trail
- No raw PII is logged (DPDP Act 2023)
- Data stays on AWS Mumbai ap-south-1
"""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import v1_router
from app.cache.redis_client import redis_client
from app.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Lifespan: startup + shutdown events
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Async context manager for application lifespan.
    - On startup: connect Redis, warm up ML models, log boot event
    - On shutdown: flush connections cleanly
    """
    # --- STARTUP ---
    logger.info("Starting Digital Fraud AI Shield API", version=settings.APP_VERSION)

    # Connect Redis cache
    await redis_client.connect()
    logger.info("Redis connected", host=settings.REDIS_HOST)

    # Warm up ML models (load into memory once, reuse across requests)
    from app.models.transaction_scorer import TransactionScorer
    from app.models.phishing_classifier import PhishingClassifier

    app.state.transaction_scorer = TransactionScorer()
    app.state.phishing_classifier = PhishingClassifier()
    logger.info("ML models loaded and warmed up")

    yield  # Application is running

    # --- SHUTDOWN ---
    await redis_client.disconnect()
    logger.info("Shutdown complete")


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------
def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""

    app = FastAPI(
        title="Digital Fraud AI Shield",
        description=(
            "AI-powered UPI fraud detection API for Indian banks. "
            "Compliant with RBI FRI mandate, DPDP Act 2023, and NPCI guidelines."
        ),
        version=settings.APP_VERSION,
        docs_url="/docs" if settings.ENVIRONMENT != "production" else None,
        redoc_url="/redoc" if settings.ENVIRONMENT != "production" else None,
        lifespan=lifespan,
    )

    # --- Middleware ---
    # CORS: restrict to known bank dashboard origins in production
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    # Trusted host protection (prevents host header injection)
    if settings.ENVIRONMENT == "production":
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=settings.TRUSTED_HOSTS,
        )

    # Request timing middleware (for SLA monitoring — target < 200ms)
    @app.middleware("http")
    async def add_process_time_header(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Process-Time-Ms"] = f"{duration_ms:.2f}"
        # Log slow requests (SLA breach > 200ms)
        if duration_ms > 200:
            logger.warning(
                "SLA breach: request exceeded 200ms",
                path=request.url.path,
                duration_ms=round(duration_ms, 2),
            )
        return response

    # --- Global exception handler ---
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error("Unhandled exception", path=request.url.path, error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error. Incident logged."},
        )

    # --- Routers ---
    app.include_router(v1_router, prefix="/api/v1")

    return app


app = create_app()
