from typing import Any, Dict


class BusinessEvaluator:

    def evaluate(
        self,
        *,
        result: Dict[str, Any],
        expected_conditions: Dict[str, Any],
    ) -> Dict[str, Any]:

        if not expected_conditions:
            return {
                "evaluation_type": "business",
                "score": 1.0,
                "passed": True,
                "metrics": {
                    "conditions_checked": 0,
                    "conditions_passed": 0,
                },
            }

        passed = 0

        for key, expected_value in expected_conditions.items():

            actual_value = result.get(key)

            if actual_value == expected_value:
                passed += 1

        total = len(expected_conditions)

        score = passed / total if total else 1.0

        return {
            "evaluation_type": "business",
            "score": round(score, 4),
            "passed": score >= 0.70,
            "metrics": {
                "conditions_checked": total,
                "conditions_passed": passed,
            },
            "expected_conditions": (expected_conditions),
        }


business_evaluator = BusinessEvaluator()
