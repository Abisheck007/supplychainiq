from typing import Any


class RiskScoringEngine:
    """
    Calculates explainable supply-chain risk scores.

    Probability and impact use a 1-5 scale.
    Final score ranges from 1 to 25.
    """

    MIN_SCORE = 1
    MAX_SCORE = 5

    SEVERITY_THRESHOLDS = {
        "low": (1, 4),
        "medium": (5, 9),
        "high": (10, 16),
        "critical": (17, 25),
    }

    @classmethod
    def validate_score(cls, value: int, field_name: str) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{field_name} must be an integer.")

        if not cls.MIN_SCORE <= value <= cls.MAX_SCORE:
            raise ValueError(
                f"{field_name} must be between " f"{cls.MIN_SCORE} and {cls.MAX_SCORE}."
            )

    @classmethod
    def calculate_score(
        cls,
        probability: int,
        impact: int,
    ) -> int:
        cls.validate_score(probability, "Probability")
        cls.validate_score(impact, "Impact")

        return probability * impact

    @classmethod
    def classify_severity(cls, score: int) -> str:
        if isinstance(score, bool) or not isinstance(score, int):
            raise ValueError("Risk score must be an integer.")

        if not 1 <= score <= 25:
            raise ValueError("Risk score must be between 1 and 25.")

        for severity, (minimum, maximum) in cls.SEVERITY_THRESHOLDS.items():
            if minimum <= score <= maximum:
                return severity

        raise ValueError("Unable to classify risk score.")

    @classmethod
    def calculate(
        cls,
        probability: int,
        impact: int,
    ) -> dict[str, Any]:
        score = cls.calculate_score(probability, impact)

        return {
            "probability": probability,
            "impact": impact,
            "risk_score": score,
            "severity": cls.classify_severity(score),
        }


risk_scoring_engine = RiskScoringEngine()
