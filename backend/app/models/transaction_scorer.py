"""
XGBoost Transaction Anomaly Scorer
=====================================
Wraps the trained XGBoost model with feature engineering and async interface.

Model training: See ml_training/train_xgboost.py
Model artifact: ml_training/artifacts/xgboost_fraud_model.pkl

Features used:
  - Transaction amount (log-normalised)
  - Hour of day (IST)
  - Day of week
  - is_new_payee flag
  - Transaction type encoded
  - Amount vs user historical average (z-score — future)
  - Device fingerprint novelty (future)
"""

import asyncio
import os
import pickle
from typing import Optional

import numpy as np

from app.config import settings
from app.core.risk_engine import MLScoreResult
from app.schemas.score import ScoreRequest
from app.utils.logger import get_logger

logger = get_logger(__name__)


class TransactionScorer:
    """
    Loads and wraps the XGBoost fraud detection model.
    Provides synchronous and async scoring interfaces.

    Usage:
        scorer = TransactionScorer()          # Load model at startup
        result = await scorer.score_async(tx) # Score per request
    """

    def __init__(self):
        self.model = None
        self._load_model()

    def _load_model(self):
        """
        Load XGBoost model from disk.
        Falls back to a stub model if artifact not found (dev mode).
        """
        model_path = settings.XGBOOST_MODEL_PATH

        if os.path.exists(model_path):
            with open(model_path, "rb") as f:
                self.model = pickle.load(f)
            logger.info("XGBoost model loaded", path=model_path)
        else:
            # Dev mode: use a heuristic stub so the API runs without a trained model
            logger.warning(
                "XGBoost model not found — using stub scorer. "
                "Run ml_training/train_xgboost.py to train the real model.",
                path=model_path,
            )
            self.model = None

    def _extract_features(self, tx: ScoreRequest) -> np.ndarray:
        """
        Converts a ScoreRequest into a numeric feature vector for XGBoost.

        Feature vector order must match training (see train_xgboost.py).
        Always add new features at the END to preserve backward compatibility.
        """
        import pytz
        ist = pytz.timezone("Asia/Kolkata")
        dt_ist = tx.timestamp.astimezone(ist)

        # Encode transaction type
        type_map = {"p2p": 0, "p2m": 1, "collect": 2, "refund": 3}
        tx_type_encoded = type_map.get(tx.transaction_type.value, 0)

        features = [
            np.log1p(tx.amount),            # Log-normalised amount
            dt_ist.hour,                     # Hour of day (IST)
            dt_ist.weekday(),               # Day of week (0=Monday)
            int(tx.is_new_payee or False),  # New payee flag
            tx_type_encoded,                 # Transaction type
        ]

        return np.array(features, dtype=np.float32).reshape(1, -1)

    def score(self, tx: ScoreRequest) -> MLScoreResult:
        """
        Synchronous scoring. Returns anomaly probability and reason codes.
        """
        features = self._extract_features(tx)

        if self.model is not None:
            # Real XGBoost model prediction
            proba = float(self.model.predict_proba(features)[0][1])
            reason_codes = self._get_reason_codes(tx, proba)
        else:
            # Stub: simple heuristic scoring for development
            proba = self._stub_score(tx)
            reason_codes = ["STUB_MODEL_IN_USE"]

        return MLScoreResult(
            score=proba,
            reason_codes=reason_codes,
        )

    async def score_async(self, tx: ScoreRequest) -> MLScoreResult:
        """
        Async wrapper — runs CPU-bound scoring in a thread pool
        to avoid blocking the FastAPI event loop.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.score, tx)

    def _stub_score(self, tx: ScoreRequest) -> float:
        """
        Heuristic stub scorer used when no trained model exists.
        Used ONLY in development — replace with trained XGBoost ASAP.
        """
        score = 0.1  # Base low risk

        if tx.amount > 50000:
            score += 0.3
        if tx.is_new_payee:
            score += 0.2
        if tx.transaction_type.value == "collect":
            score += 0.2

        return min(1.0, score)

    def _get_reason_codes(self, tx: ScoreRequest, proba: float) -> list:
        """
        Generate human-readable reason codes from feature importances.
        These help fraud analysts understand why a transaction was flagged.
        """
        codes = []
        if proba > 0.7:
            codes.append("ML_HIGH_ANOMALY_SCORE")
        elif proba > 0.4:
            codes.append("ML_MODERATE_ANOMALY_SCORE")

        if tx.amount > 50000:
            codes.append("LARGE_AMOUNT")
        if tx.is_new_payee:
            codes.append("FIRST_TIME_PAYEE")

        return codes
