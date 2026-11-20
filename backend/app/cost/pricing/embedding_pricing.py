"""Configured USD price per 1,000 embedding tokens (example rates only)."""
from __future__ import annotations

from typing import Dict

PRICING_VERSION = "example-config-v1"
EMBEDDING_PRICING: Dict[str, float] = {
    "text-embedding-3-small": 0.00002,
    "text-embedding-3-large": 0.00013,
}


def get_embedding_price(model_name: str) -> float:
    model_name = model_name.strip()
    if model_name not in EMBEDDING_PRICING:
        raise ValueError(f"No configured embedding pricing for model: {model_name!r}")
    return EMBEDDING_PRICING[model_name]
