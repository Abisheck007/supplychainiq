from typing import Any, Dict

from app.evaluation.evaluators.answer_evaluator import (
    answer_evaluator,
)
from app.evaluation.evaluators.rag_evaluator import (
    rag_evaluator,
)
from app.evaluation.evaluators.agent_evaluator import (
    agent_evaluator,
)
from app.evaluation.evaluators.workflow_evaluator import (
    workflow_evaluator,
)
from app.evaluation.evaluators.business_evaluator import (
    business_evaluator,
)

from app.evaluation.quality_gate import (
    quality_gate,
)


class EvaluationError(Exception):
    pass


class EvaluationEngine:

    async def evaluate(
        self,
        *,
        evaluation_type: str,
        data: Dict[str, Any],
    ) -> Dict[str, Any]:

        try:

            if evaluation_type == "answer":

                result = answer_evaluator.evaluate(
                    expected_answer=data.get("expected_answer"),
                    actual_answer=data.get("actual_answer"),
                )

            elif evaluation_type == "rag":

                result = rag_evaluator.evaluate(
                    query=data.get("query", ""),
                    answer=data.get("answer", ""),
                    contexts=data.get(
                        "contexts",
                        [],
                    ),
                )

            elif evaluation_type == "agent":

                result = agent_evaluator.evaluate(
                    expected_agent=data.get(
                        "expected_agent",
                        "",
                    ),
                    actual_agent=data.get(
                        "actual_agent",
                        "",
                    ),
                    expected_tools=data.get(
                        "expected_tools",
                        [],
                    ),
                    actual_tools=data.get(
                        "actual_tools",
                        [],
                    ),
                    success=data.get(
                        "success",
                        True,
                    ),
                )

            elif evaluation_type == "workflow":

                result = workflow_evaluator.evaluate(
                    expected_steps=data.get(
                        "expected_steps",
                        [],
                    ),
                    completed_steps=data.get(
                        "completed_steps",
                        [],
                    ),
                    failed_steps=data.get(
                        "failed_steps",
                        [],
                    ),
                )

            elif evaluation_type == "business":

                result = business_evaluator.evaluate(
                    result=data.get(
                        "result",
                        {},
                    ),
                    expected_conditions=data.get(
                        "expected_conditions",
                        {},
                    ),
                )

            else:

                raise EvaluationError(
                    f"Unsupported evaluation type: " f"{evaluation_type}"
                )

            gate = quality_gate.check(result)

            return {
                "success": True,
                "evaluation_type": evaluation_type,
                "score": result["score"],
                "passed": result["passed"],
                "metrics": result.get(
                    "metrics",
                    {},
                ),
                "quality_gate": gate,
                "details": result,
            }

        except EvaluationError:
            raise

        except Exception as exc:

            raise EvaluationError(f"Evaluation failed: {str(exc)}") from exc


evaluation_engine = EvaluationEngine()
