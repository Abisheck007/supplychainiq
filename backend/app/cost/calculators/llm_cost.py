from typing import Any, Dict

from app.cost.pricing.model_pricing import (
    get_model_pricing,
)

from app.observability.metrics import (
    record_cost,
)

from app.observability.tracing import (
    get_current_trace_id,
    span,
)


class LLMCostCalculator:

    def calculate(
        self,
        *,
        model_name: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cached_tokens: int = 0,
    ) -> Dict[str, Any]:

        trace_id = get_current_trace_id()

        with span(
            "supplychain.cost.llm",
            {
                "cost.type": "llm",
                "cost.model": model_name,
                "cost.input_tokens": input_tokens,
                "cost.output_tokens": output_tokens,
                "cost.cached_tokens": cached_tokens,
                "supplychain.trace_id": trace_id,
            },
        ) as cost_span:

            pricing = get_model_pricing(model_name)

            input_cost = (input_tokens / 1000) * pricing["input_per_1k"]

            output_cost = (output_tokens / 1000) * pricing["output_per_1k"]

            cached_cost = (cached_tokens / 1000) * pricing["cached_per_1k"]

            total_cost = input_cost + output_cost + cached_cost

            rounded_total_cost = round(
                total_cost,
                8,
            )

            cost_span.set_attribute(
                "cost.input_amount",
                str(round(input_cost, 8)),
            )

            cost_span.set_attribute(
                "cost.output_amount",
                str(round(output_cost, 8)),
            )

            cost_span.set_attribute(
                "cost.cached_amount",
                str(round(cached_cost, 8)),
            )

            cost_span.set_attribute(
                "cost.total",
                str(rounded_total_cost),
            )

            record_cost(
                cost_type="llm",
                amount=rounded_total_cost,
                model_name=model_name,
            )

            return {
                "model_name": model_name,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cached_tokens": cached_tokens,
                "input_cost": round(
                    input_cost,
                    8,
                ),
                "output_cost": round(
                    output_cost,
                    8,
                ),
                "cached_cost": round(
                    cached_cost,
                    8,
                ),
                "total_cost": rounded_total_cost,
            }


llm_cost_calculator = LLMCostCalculator()
