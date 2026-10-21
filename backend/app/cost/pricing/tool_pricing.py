from typing import Dict

TOOL_PRICING: Dict[str, float] = {
    "default": 0.0,
    "get_inventory": 0.0,
    "get_supplier": 0.0,
    "get_purchase_order": 0.001,
    "supplier_external_api": 0.01,
    "maps_api": 0.005,
}


def get_tool_price(
    tool_name: str,
) -> float:

    return TOOL_PRICING.get(
        tool_name,
        TOOL_PRICING["default"],
    )
