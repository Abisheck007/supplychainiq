from typing import Any, Dict

from app.evaluation.metrics.llm_metrics import (
    answer_quality_score,
)


class AnswerEvaluator:

    def evaluate(
        self,
        *,
        expected_answer: Any,
        actual_answer: Any,
    ) -> Dict[str, Any]:

        metrics = answer_quality_score(
            expected_answer,
            actual_answer,
        )

        return {
            "evaluation_type": "answer",
            "score": metrics["score"],
            "passed": metrics["score"] >= 0.70,
            "metrics": metrics,
            "expected_answer": expected_answer,
            "actual_answer": actual_answer,
        }


answer_evaluator = AnswerEvaluator()
