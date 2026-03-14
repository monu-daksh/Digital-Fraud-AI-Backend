"""
Phishing Detection Endpoints
==============================
POST /api/v1/phishing/sms  — Classify Hindi/English phishing SMS
POST /api/v1/phishing/url  — Check if a URL is a phishing site

Uses IndicBERT (multilingual BERT fine-tuned on Indian text) for SMS.
Uses URL feature extraction + ML classifier for URLs.
"""

from fastapi import APIRouter, Depends, Request
from typing import Annotated

from app.dependencies import verify_api_key
from app.schemas.phishing import SMSRequest, SMSResponse, URLRequest, URLResponse
from app.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post(
    "/sms",
    response_model=SMSResponse,
    summary="Classify an SMS as phishing or legitimate",
    description=(
        "Supports Hindi, Hinglish, and English SMS text. "
        "Uses IndicBERT fine-tuned on I4C NCRP phishing dataset."
    ),
)
async def classify_sms(
    payload: SMSRequest,
    request: Request,
    _: Annotated[str, Depends(verify_api_key)],
):
    """
    Classifies an SMS message as phishing or legitimate.
    Returns confidence score and detected phishing patterns.
    """
    classifier = request.app.state.phishing_classifier
    result = await classifier.classify_sms(payload.text, payload.sender)

    logger.info("SMS classified", label=result.label, confidence=result.confidence)
    return result


@router.post(
    "/url",
    response_model=URLResponse,
    summary="Check if a URL is a phishing or scam site",
)
async def classify_url(
    payload: URLRequest,
    request: Request,
    _: Annotated[str, Depends(verify_api_key)],
):
    """
    Checks a URL for phishing indicators:
    - Domain age and registrar analysis
    - Lookalike domain detection (e.g. npci-secure.xyz vs npci.org.in)
    - Known phishing URL database lookup
    - ML-based URL feature analysis
    """
    classifier = request.app.state.phishing_classifier
    result = await classifier.classify_url(payload.url)

    logger.info("URL classified", label=result.label, url_hash=hash(payload.url))
    return result
