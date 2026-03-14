"""
API v1 Router Aggregator
=========================
Collects all v1 sub-routers into a single router.
Add new feature routers here as the product grows.
"""

from fastapi import APIRouter

from app.api.v1 import health, phishing, report, score

v1_router = APIRouter()

# Health check — no auth required (used by load balancer)
v1_router.include_router(health.router, tags=["Health"])

# Core fraud detection endpoints — API key required
v1_router.include_router(score.router, prefix="/score", tags=["Transaction Scoring"])
v1_router.include_router(phishing.router, prefix="/phishing", tags=["Phishing Detection"])
v1_router.include_router(report.router, prefix="/report", tags=["Fraud Reporting"])
