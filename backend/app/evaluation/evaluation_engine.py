from typing import Any, Dict
import logging
from app.observability.execution import execution_span
from app.observability.metrics import (
    record_evaluation,
    record_evaluation_outcome,
    start_timer,
    elapsed_ms,
)

logger = logging.getLogger(__name__)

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


def _validate_data(kind: str, data: Dict[str, Any]) -> None:
    """Reject vacuous evidence without modifying the existing scoring formulas."""

    def require(condition, message):
        if not condition:
            raise EvaluationError(message)

    def text(value):
        return isinstance(value, str) and bool(value.strip())

    def strings(value):
        return isinstance(value, list) and all(text(item) for item in value)

    require(isinstance(data, dict), "Evaluation data must be an object")
    if kind == "answer":
        require(
            data.get("expected_answer") is not None
            and bool(str(data["expected_answer"]).strip())
            and "actual_answer" in data,
            "Expected and actual answers are required",
        )
    elif kind == "rag":
        require(
            text(data.get("query"))
            and isinstance(data.get("answer"), str)
            and strings(data.get("contexts")),
            "RAG evaluation requires query, answer and a contexts list",
        )
    elif kind == "agent":
        require(
            text(data.get("expected_agent"))
            and isinstance(data.get("actual_agent"), str)
            and type(data.get("success")) is bool
            and strings(data.get("expected_tools", []))
            and strings(data.get("actual_tools")),
            "Agent evaluation requires agent identities, actual tools and boolean success",
        )
    elif kind == "workflow":
        require(
            strings(data.get("expected_steps"))
            and bool(data["expected_steps"])
            and strings(data.get("completed_steps"))
            and strings(data.get("failed_steps", [])),
            "Workflow evaluation requires expected and completed steps",
        )
    elif kind == "business":
        require(
            isinstance(data.get("result"), dict)
            and isinstance(data.get("expected_conditions"), dict)
            and bool(data["expected_conditions"]),
            "Business evaluation requires expected conditions and result",
        )


class EvaluationEngine:

    async def evaluate(
        self,
        *,
        evaluation_type: str,
        data: Dict[str, Any],
    ) -> Dict[str, Any]:

        if not isinstance(evaluation_type, str) or evaluation_type not in {
            "answer",
            "rag",
            "agent",
            "workflow",
            "business",
        }:
            raise EvaluationError("Unsupported evaluation type")
        _validate_data(evaluation_type, data)
        start = start_timer()
        outcome = "error"
        with execution_span(
            "supplychain.evaluation.execution", {"evaluation.type": evaluation_type}
        ) as current:
            try:
                record_evaluation(evaluation_type=evaluation_type)
            except Exception:
                logger.warning("Evaluation counter recording failed")
            try:
                result = await self._evaluate(
                    evaluation_type=evaluation_type, data=data
                )
                outcome = "passed" if result["passed"] else "failed"
                return result
            finally:
                current.set_attribute("evaluation.outcome", outcome)
                try:
                    record_evaluation_outcome(
                        evaluation_type, outcome, elapsed_ms(start)
                    )
                except Exception:
                    logger.warning("Evaluation outcome recording failed")

    async def _evaluate(
        self, *, evaluation_type: str, data: Dict[str, Any]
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

            raise EvaluationError("Evaluation failed") from exc


evaluation_engine = EvaluationEngine()
