"""
Tests for POST /api/v1/score endpoint.

Run:
    pytest tests/ -v
"""

import pytest
from datetime import datetime
from httpx import AsyncClient, ASGITransport

from app.main import app


@pytest.fixture
def sample_transaction():
    return {
        "transaction_ref": "TXN2024031412345678",
        "payer_upi_id": "sender@paytm",
        "payee_upi_id": "receiver@ybl",
        "payer_phone": "9876543210",
        "payee_phone": "9123456789",
        "amount": 5000.0,
        "transaction_type": "p2p",
        "timestamp": datetime.utcnow().isoformat(),
        "is_new_payee": False,
    }


@pytest.fixture
def suspicious_transaction():
    """Large amount to new payee via collect — should score high."""
    return {
        "transaction_ref": "TXN2024031498765432",
        "payer_upi_id": "victim@paytm",
        "payee_upi_id": "scammer@ybl",
        "payer_phone": "9876543211",
        "payee_phone": "9000000001",
        "amount": 100000.0,  # Rs.1 Lakh
        "transaction_type": "collect",
        "timestamp": datetime.utcnow().isoformat(),
        "is_new_payee": True,
    }


@pytest.mark.asyncio
async def test_score_valid_transaction(sample_transaction):
    """Normal transaction should return a valid score response."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/score/",
            json=sample_transaction,
            headers={"X-API-Key": "dev-key-change-in-production"},
        )

    assert response.status_code == 200
    data = response.json()
    assert "risk_score" in data
    assert 0 <= data["risk_score"] <= 100
    assert data["action"] in ["allow", "warn", "block"]
    assert isinstance(data["reason_codes"], list)


@pytest.mark.asyncio
async def test_score_suspicious_transaction(suspicious_transaction):
    """High-risk transaction should score > 40."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/score/",
            json=suspicious_transaction,
            headers={"X-API-Key": "dev-key-change-in-production"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["risk_score"] > 40, "Suspicious transaction should score > 40"


@pytest.mark.asyncio
async def test_score_invalid_phone():
    """Invalid phone number should return 422 validation error."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/score/",
            json={
                "transaction_ref": "TXN001",
                "payer_upi_id": "a@b",  # Too short
                "payee_upi_id": "c@d",  # Too short
                "payer_phone": "1234567890",  # Starts with 1 — invalid
                "payee_phone": "9876543210",
                "amount": 100.0,
                "transaction_type": "p2p",
            },
            headers={"X-API-Key": "dev-key-change-in-production"},
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_score_missing_api_key(sample_transaction):
    """Missing API key should return 401."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/api/v1/score/", json=sample_transaction)

    assert response.status_code == 401
