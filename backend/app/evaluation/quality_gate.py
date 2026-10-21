from typing import Any, Dict


class QualityGate:

    DEFAULT_THRESHOLD = 0.70

    def check(
        self,
        evaluation_result: Dict[str, Any],
        threshold: float | None = None,
    ) -> Dict[str, Any]:

        threshold = threshold if threshold is not None else self.DEFAULT_THRESHOLD

        score = float(
            evaluation_result.get(
                "score",
                0.0,
            )
        )

        passed = score >= threshold

        return {
            "passed": passed,
            "score": round(score, 4),
            "threshold": threshold,
            "decision": ("PASS" if passed else "FAIL"),
        }


quality_gate = QualityGate()
