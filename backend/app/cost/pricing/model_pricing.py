from typing import Dict

MODEL_PRICING: Dict[str, Dict[str, float]] = {
    # ---------------------------------------------------------
    # Example pricing configuration.
    # Replace these values with the actual provider pricing
    # you choose for SupplyChainIQ.
    # ---------------------------------------------------------
    "default": {
        "input_per_1k": 0.001,
        "output_per_1k": 0.002,
        "cached_per_1k": 0.0005,
    },
    "gpt-4o-mini": {
        "input_per_1k": 0.00015,
        "output_per_1k": 0.00060,
        "cached_per_1k": 0.000075,
    },
    "gpt-4o": {
        "input_per_1k": 0.00250,
        "output_per_1k": 0.01000,
        "cached_per_1k": 0.00125,
    },
}


def get_model_pricing(
    model_name: str,
) -> Dict[str, float]:

    return MODEL_PRICING.get(
        model_name,
        MODEL_PRICING["default"],
    )
