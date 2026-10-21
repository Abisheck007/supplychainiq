from typing import Any, Dict, List

from app.evaluation.metrics.rag_metrics import (
    rag_quality_score,
)


class RAGEvaluator:

    def evaluate(
        self,
        *,
        query: str,
        answer: str,
        contexts: List[str],
    ) -> Dict[str, Any]:

        metrics = rag_quality_score(
            query=query,
            answer=answer,
            contexts=contexts,
        )

        return {
            "evaluation_type": "rag",
            "score": metrics["score"],
            "passed": metrics["score"] >= 0.70,
            "metrics": metrics,
            "query": query,
            "contexts_count": len(contexts),
        }


rag_evaluator = RAGEvaluator()
