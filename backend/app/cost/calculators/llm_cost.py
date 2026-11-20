"""Compute an LLM usage estimate using provider-style inclusive cached tokens.

Here input_tokens includes cached_tokens. Actual provider usage and pricing
should be verified before use for billing. This calculator is intentionally
pure: it does not emit a cost metric before the database insert succeeds.
"""
from __future__ import annotations

from typing import Any, Dict
from app.cost.money import nonnegative_decimal, whole_tokens, usd
from app.cost.pricing.model_pricing import PRICING_VERSION, get_model_pricing
from app.observability.tracing import get_current_trace_id, span


class LLMCostCalculator:
    def calculate(
        self, *, model_name: str, input_tokens: int = 0,
        output_tokens: int = 0, cached_tokens: int = 0,
    ) -> Dict[str, Any]:
        input_tokens = whole_tokens(input_tokens, name="input_tokens")
        output_tokens = whole_tokens(output_tokens, name="output_tokens")
        cached_tokens = whole_tokens(cached_tokens, name="cached_tokens")
        if cached_tokens > input_tokens:
            raise ValueError("cached_tokens cannot exceed input_tokens")

        pricing = get_model_pricing(model_name)
        uncached_input_tokens = input_tokens - cached_tokens
        with span("supplychain.cost.llm", {
            "cost.type": "llm", "cost.model": model_name,
            "cost.input_tokens": input_tokens,
            "cost.output_tokens": output_tokens,
            "cost.cached_tokens": cached_tokens,
            "supplychain.trace_id": get_current_trace_id(),
        }) as cost_span:
            input_cost = (nonnegative_decimal(uncached_input_tokens) / 1000) * nonnegative_decimal(pricing["input_per_1k"])
            output_cost = (nonnegative_decimal(output_tokens) / 1000) * nonnegative_decimal(pricing["output_per_1k"])
            cached_cost = (nonnegative_decimal(cached_tokens) / 1000) * nonnegative_decimal(pricing["cached_per_1k"])
            total = usd(input_cost + output_cost + cached_cost)
            cost_span.set_attribute("cost.total", str(total))
            cost_span.set_attribute("cost.currency", "USD")
            return {
                "model_name": model_name,
                "input_tokens": input_tokens,
                "uncached_input_tokens": uncached_input_tokens,
                "output_tokens": output_tokens,
                "cached_tokens": cached_tokens,
                "input_cost": usd(input_cost),
                "output_cost": usd(output_cost),
                "cached_cost": usd(cached_cost),
                "total_cost": total,
                "currency": "USD",
                "pricing_version": PRICING_VERSION,
                "is_estimate": True,
            }


llm_cost_calculator = LLMCostCalculator()
