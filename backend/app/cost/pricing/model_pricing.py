"""Configured USD prices per 1,000 tokens.

IMPORTANT: Values below are copied from the existing SupplyChainIQ sample
configuration. They are NOT live or verified provider billing rates. Replace
with your provider's contracted rates before showing production spending.
"""
from __future__ import annotations

from typing import Dict

PRICING_VERSION = "example-config-v1"
MODEL_PRICING: Dict[str, Dict[str, float]] = {
    "gpt-4o-mini": {"input_per_1k": 0.00015, "output_per_1k": 0.00060,
                    "cached_per_1k": 0.000075},
    "gpt-4o": {"input_per_1k": 0.00250, "output_per_1k": 0.01000,
               "cached_per_1k": 0.00125},
}


def get_model_pricing(model_name: str) -> Dict[str, float]:
    model_name = model_name.strip()
    if model_name not in MODEL_PRICING:
        raise ValueError(f"No configured LLM pricing for model: {model_name!r}")
    return dict(MODEL_PRICING[model_name])
