from typing import Dict

EMBEDDING_PRICING: Dict[str, float] = {
    "default": 0.0001,
    "text-embedding-3-small": 0.00002,
    "text-embedding-3-large": 0.00013,
}


def get_embedding_price(
    model_name: str,
) -> float:

    return EMBEDDING_PRICING.get(
        model_name,
        EMBEDDING_PRICING["default"],
    )
