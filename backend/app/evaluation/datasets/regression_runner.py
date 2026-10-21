from typing import Any, Dict, List

from app.evaluation.evaluation_engine import (
    evaluation_engine,
)


class RegressionRunner:

    async def run(
        self,
        *,
        evaluation_type: str,
        samples: List[Dict[str, Any]],
    ) -> Dict[str, Any]:

        results = []

        for sample in samples:

            result = await evaluation_engine.evaluate(
                evaluation_type=evaluation_type,
                data=sample,
            )

            results.append(result)

        if results:

            average_score = sum(item["score"] for item in results) / len(results)

            passed_count = sum(1 for item in results if item["passed"])

        else:

            average_score = 0.0
            passed_count = 0

        return {
            "success": True,
            "evaluation_type": evaluation_type,
            "total_samples": len(results),
            "passed_samples": passed_count,
            "failed_samples": (len(results) - passed_count),
            "average_score": round(
                average_score,
                4,
            ),
            "results": results,
        }


regression_runner = RegressionRunner()
