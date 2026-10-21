from typing import Any, Dict, List

from app.observability.tracing import (
    get_current_trace_id,
    span,
)


class CostOptimizer:

    def choose_model(
        self,
        *,
        candidates: List[Dict[str, Any]],
        max_cost: float | None = None,
    ) -> Dict[str, Any]:

        trace_id = get_current_trace_id()

        with span(
            "supplychain.cost.optimize",
            {
                "cost.type": "model_optimization",
                "cost.candidate_count": len(candidates),
                "cost.max_cost": max_cost,
                "supplychain.trace_id": trace_id,
            },
        ) as optimization_span:

            if not candidates:

                optimization_span.set_attribute(
                    "cost.optimization.status",
                    "failed",
                )

                raise ValueError("No model candidates provided")

            valid_candidates = candidates

            if max_cost is not None:

                valid_candidates = [
                    candidate
                    for candidate in candidates
                    if float(
                        candidate.get(
                            "estimated_cost",
                            0.0,
                        )
                    )
                    <= max_cost
                ]

            if not valid_candidates:

                optimization_span.set_attribute(
                    "cost.optimization.status",
                    "no_valid_candidate",
                )

                return {
                    "selected": False,
                    "reason": ("No model satisfies " "the cost constraint"),
                }

            selected = min(
                valid_candidates,
                key=lambda item: float(
                    item.get(
                        "estimated_cost",
                        0.0,
                    )
                ),
            )

            selected_model = selected.get(
                "model_name",
                selected.get("model"),
            )

            selected_cost = float(
                selected.get(
                    "estimated_cost",
                    0.0,
                )
            )

            optimization_span.set_attribute(
                "cost.optimization.status",
                "success",
            )

            optimization_span.set_attribute(
                "cost.selected_model",
                str(selected_model),
            )

            optimization_span.set_attribute(
                "cost.selected_estimated_cost",
                str(selected_cost),
            )

            return {
                "selected": True,
                "model": selected,
            }


cost_optimizer = CostOptimizer()
