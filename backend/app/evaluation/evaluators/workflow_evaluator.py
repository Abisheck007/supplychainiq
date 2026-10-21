from typing import Any, Dict, List


class WorkflowEvaluator:

    def evaluate(
        self,
        *,
        expected_steps: List[str],
        completed_steps: List[str],
        failed_steps: List[str] | None = None,
    ) -> Dict[str, Any]:

        failed_steps = failed_steps or []

        expected = set(expected_steps)

        completed = set(completed_steps)

        if not expected:
            completion_score = 1.0
        else:
            completion_score = len(expected.intersection(completed)) / len(expected)

        failure_penalty = 0.2 if failed_steps else 0.0

        score = max(
            0.0,
            completion_score - failure_penalty,
        )

        return {
            "evaluation_type": "workflow",
            "score": round(score, 4),
            "passed": score >= 0.70,
            "metrics": {
                "completion_score": round(
                    completion_score,
                    4,
                ),
                "failed_steps": len(failed_steps),
            },
            "expected_steps": expected_steps,
            "completed_steps": completed_steps,
            "failed_steps": failed_steps,
        }


workflow_evaluator = WorkflowEvaluator()
