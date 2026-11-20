"""Configured USD price per invocation, using existing project estimates.

Zero-cost tools are explicitly listed; unknown tools are NEVER assumed free.
"""
from __future__ import annotations

from typing import Dict

PRICING_VERSION = "example-config-v1"
TOOL_PRICING: Dict[str, float] = {
    "get_inventory": 0.0,
    "get_supplier": 0.0,
    "get_purchase_order": 0.001,
    "supplier_external_api": 0.01,
    "maps_api": 0.005,
}


def get_tool_price(tool_name: str) -> float:
    tool_name = tool_name.strip()
    if tool_name not in TOOL_PRICING:
        raise ValueError(f"No configured price for tool: {tool_name!r}")
    return TOOL_PRICING[tool_name]
