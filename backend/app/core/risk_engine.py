"""
Risk Score Aggregation Engine
================================
Combines signals from multiple detectors into a single risk score (0-100).

Weighting logic:
  - DoT FRI score:          30% weight (regulatory signal)
  - ML anomaly score:       50% weight (core IP)
  - Rule-based flags:       20% weight (fast heuristics)

Future: Replace fixed weights with a meta-learner (LightGBM layer).
"""

from dataclasses import dataclass, field
from typing import List, Optional

from app.config import settings
from app.schemas.score import RiskAction, ScoreRequest, ScoreResponse
from app.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class MLScoreResult:
    """Output from the XGBoost transaction scorer."""
    score: float            # Raw anomaly probability 0.0-1.0
    feature_contributions: dict = field(default_factory=dict)
    reason_codes: List[str] = field(default_factory=list)


class RiskEngine:
    """
    Aggregates multiple fraud signals into a single risk score.
    Designed to be extended — add new detector outputs without breaking existing logic.
    """

    # Weights for each signal source (must sum to 1.0)
    WEIGHTS = {
        "ml_anomaly": 0.50,
        "fri": 0.30,
        "rules": 0.20,
    }

    def aggregate(
        self,
        transaction: ScoreRequest,
        ml_score: MLScoreResult,
        fri_score: Optional[int],
    ) -> ScoreResponse:
        """
        Combines ML anomaly score, DoT FRI score, and rule-based flags
        into a final 0-100 risk score with recommended action.

        Args:
            transaction: The original UPI transaction payload
            ml_score: XGBoost model output (probability 0-1)
            fri_score: DoT FRI phone risk score (0-100), or None if API failed

        Returns:
            ScoreResponse with aggregated score, action, and reason codes
        """
        reason_codes: List[str] = list(ml_score.reason_codes)

        # --- Signal 1: ML anomaly score (0-100 normalised) ---
        ml_component = ml_score.score * 100 * self.WEIGHTS["ml_anomaly"]

        # --- Signal 2: DoT FRI score ---
        if fri_score is not None:
            fri_component = fri_score * self.WEIGHTS["fri"]
            if fri_score > 60:
                reason_codes.append("HIGH_FRI_SCORE")
        else:
            # FRI API unavailable — fall back to ML weight only, redistribute
            fri_component = 0
            ml_component = ml_score.score * 100 * (self.WEIGHTS["ml_anomaly"] + self.WEIGHTS["fri"])
            reason_codes.append("FRI_UNAVAILABLE_FALLBACK")

        # --- Signal 3: Rule-based heuristics ---
        rule_score, rule_codes = self._apply_rules(transaction)
        rule_component = rule_score * self.WEIGHTS["rules"]
        reason_codes.extend(rule_codes)

        # Final aggregated score (capped 0-100)
        final_score = round(min(100, ml_component + fri_component + rule_component))

        # Determine recommended action
        action = self._get_action(final_score)

        # Add action-specific reason codes
        if action == RiskAction.BLOCK:
            reason_codes.append("SCORE_EXCEEDS_BLOCK_THRESHOLD")
        elif action == RiskAction.WARN:
            reason_codes.append("SCORE_IN_WARN_RANGE")

        logger.debug(
            "Risk score aggregated",
            final_score=final_score,
            ml_component=round(ml_component, 2),
            fri_component=round(fri_component, 2),
            rule_component=round(rule_component, 2),
        )

        return ScoreResponse(
            transaction_ref=transaction.transaction_ref,
            risk_score=final_score,
            action=action,
            reason_codes=list(set(reason_codes)),  # Deduplicate
            confidence=ml_score.score,
            fri_score=fri_score,
        )

    def _apply_rules(self, tx: ScoreRequest) -> tuple[float, List[str]]:
        """
        Fast rule-based fraud heuristics (deterministic, explainable).
        Returns a raw score 0-100 and list of triggered rule codes.

        These rules are intentionally simple and fast — they run before ML.
        Add new rules here as fraud patterns evolve.
        """
        score = 0.0
        codes: List[str] = []

        # Rule 1: Large amount to new payee (common in impersonation scams)
        if tx.is_new_payee and tx.amount > 10000:
            score += 40
            codes.append("NEW_PAYEE_LARGE_AMOUNT")

        # Rule 2: Collect request (pull payments — higher fraud risk)
        if tx.transaction_type == "collect":
            score += 20
            codes.append("COLLECT_REQUEST_TYPE")

        # Rule 3: Round number large amounts (Rs.50K, Rs.1L etc.) — common in scams
        if tx.amount >= 50000 and tx.amount % 10000 == 0:
            score += 15
            codes.append("ROUND_LARGE_AMOUNT")

        # Rule 4: Unusual hour (2 AM-5 AM IST) — common in account-takeover fraud
        from datetime import timezone
        import pytz
        ist = pytz.timezone("Asia/Kolkata")
        hour_ist = tx.timestamp.astimezone(ist).hour
        if 2 <= hour_ist <= 5:
            score += 10
            codes.append("UNUSUAL_HOUR_IST")

        return min(100.0, score), codes

    def _get_action(self, score: int) -> RiskAction:
        """Maps risk score to recommended action."""
        if score < settings.RISK_THRESHOLD_ALLOW:
            return RiskAction.ALLOW
        elif score < settings.RISK_THRESHOLD_WARN:
            return RiskAction.WARN
        else:
            return RiskAction.BLOCK
