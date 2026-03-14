"""
IndicBERT Phishing SMS/URL Classifier
========================================
Classifies Hindi + English SMS messages and URLs as phishing or legitimate.

Model: IndicBERT (ai4bharat/indic-bert) fine-tuned on I4C NCRP phishing data.
Training: See ml_training/train_indicbert.py

Supported languages: Hindi, English, Hinglish (code-mixed)
"""

import asyncio
import os
import re
from typing import Optional

from app.config import settings
from app.schemas.phishing import PhishingLabel, SMSResponse, URLResponse
from app.utils.logger import get_logger

logger = get_logger(__name__)

# Known phishing patterns in Indian context (rule-based pre-filter)
PHISHING_PATTERNS = [
    r"(?i)(KYC|aadhar|pan)\s*(update|verify|expire|block)",
    r"(?i)(account|card)\s*(suspend|block|freeze)",
    r"(?i)click\s+here\s+to\s+(verify|update|claim)",
    r"(?i)(win|won|prize|lottery|reward)\s*Rs?\.?\s*\d+",
    r"(?i)(OTP|password|PIN)\s*(share|send|enter)",
    r"(?i)(income\s*tax|it\s*dept|IT\s*department)\s*(notice|alert|arrest)",
    r"(?i)(ED|CBI|police)\s*(case|FIR|arrested)",  # Digital arrest scam pattern
]

# Lookalike domain patterns (targets Indian banks/govt)
LOOKALIKE_DOMAINS = [
    "sbi-", "hdfc-", "icici-", "axis-", "paytm-", "npci-",
    "uidai-", "incometax-", "gov-in", "rbi-"
]


class PhishingClassifier:
    """
    Phishing classifier supporting SMS text and URL inputs.
    Uses IndicBERT for text classification + rule-based URL analysis.
    """

    def __init__(self):
        self.model = None
        self.tokenizer = None
        self._load_model()

    def _load_model(self):
        """
        Load IndicBERT model from local path or HuggingFace Hub.
        Falls back to rule-based classifier in dev mode.
        """
        model_path = settings.INDICBERT_MODEL_PATH

        if os.path.exists(model_path):
            try:
                from transformers import AutoTokenizer, AutoModelForSequenceClassification
                self.tokenizer = AutoTokenizer.from_pretrained(model_path)
                self.model = AutoModelForSequenceClassification.from_pretrained(model_path)
                self.model.eval()
                logger.info("IndicBERT model loaded", path=model_path)
            except Exception as e:
                logger.error("Failed to load IndicBERT model", error=str(e))
                self.model = None
        else:
            logger.warning(
                "IndicBERT model not found — using rule-based classifier. "
                "Run ml_training/train_indicbert.py to train the real model."
            )

    async def classify_sms(self, text: str, sender: Optional[str] = None) -> SMSResponse:
        """Classify SMS as phishing or legitimate."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._classify_sms_sync, text, sender)

    def _classify_sms_sync(self, text: str, sender: Optional[str]) -> SMSResponse:
        """Synchronous SMS classification (run in thread pool)."""
        detected_patterns = []

        # Step 1: Rule-based pattern matching (fast pre-filter)
        for pattern in PHISHING_PATTERNS:
            if re.search(pattern, text):
                detected_patterns.append(pattern)

        # Step 2: ML model (if available)
        if self.model and self.tokenizer:
            import torch
            inputs = self.tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
            with torch.no_grad():
                logits = self.model(**inputs).logits
            proba = torch.softmax(logits, dim=1)[0][1].item()  # P(phishing)
        else:
            # Rule-based fallback: if patterns found, high probability
            proba = min(0.95, 0.3 + len(detected_patterns) * 0.25)

        # Determine label
        if proba >= 0.7:
            label = PhishingLabel.PHISHING
            action = "Block this SMS. Do not click any links or share OTP."
        elif proba >= 0.4:
            label = PhishingLabel.SUSPICIOUS
            action = "Treat with caution. Verify sender before acting."
        else:
            label = PhishingLabel.LEGITIMATE
            action = "SMS appears legitimate."

        return SMSResponse(
            label=label,
            confidence=round(proba, 4),
            detected_patterns=[p.split("(")[1].split(")")[0] if "(" in p else p for p in detected_patterns[:5]],
            recommended_action=action,
        )

    async def classify_url(self, url: str) -> URLResponse:
        """Classify a URL as phishing or safe."""
        risk_indicators = []
        score = 0.0

        # Check for HTTP (no HTTPS)
        if url.startswith("http://"):
            risk_indicators.append("MISSING_HTTPS")
            score += 0.2

        # Check for lookalike domain patterns
        domain = url.split("/")[2].lower() if len(url.split("/")) > 2 else url
        for pattern in LOOKALIKE_DOMAINS:
            if pattern in domain:
                risk_indicators.append("LOOKALIKE_DOMAIN")
                score += 0.4
                break

        # Check for URL shorteners (often used in phishing)
        shorteners = ["bit.ly", "tinyurl", "t.co", "goo.gl", "tiny.cc"]
        if any(s in domain for s in shorteners):
            risk_indicators.append("URL_SHORTENER")
            score += 0.2

        # Check for suspicious TLDs common in phishing
        suspicious_tlds = [".xyz", ".top", ".click", ".work", ".gq", ".tk"]
        if any(url.endswith(tld) for tld in suspicious_tlds):
            risk_indicators.append("SUSPICIOUS_TLD")
            score += 0.3

        score = min(1.0, score)

        if score >= 0.6:
            label = PhishingLabel.PHISHING
        elif score >= 0.3:
            label = PhishingLabel.SUSPICIOUS
        else:
            label = PhishingLabel.LEGITIMATE

        return URLResponse(
            url=url,
            label=label,
            confidence=round(score, 4),
            risk_indicators=risk_indicators,
            safe_to_visit=(label == PhishingLabel.LEGITIMATE),
        )
