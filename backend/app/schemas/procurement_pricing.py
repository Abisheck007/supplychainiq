"""Versioned workflow pricing; purchase-order tool amount is an order total.

Historical proposals must not be reinterpreted automatically.
"""

from decimal import Decimal, InvalidOperation, localcontext
import math
from typing import Any

PRICING_VERSION = 2


def _money(value: Any) -> Decimal:
    if type(value) not in (int, float):
        raise ValueError("Monetary values must be numeric.")
    try:
        if not math.isfinite(value) or value <= 0:
            raise ValueError("Monetary values must be finite and positive.")
        amount = Decimal(str(value))
        # Exact cents, without silently rounding a price or a total.
        if amount.as_tuple().exponent < -2 and amount != amount.quantize(
            Decimal("0.01")
        ):
            raise ValueError("Monetary values must have at most two decimal places.")
        return amount
    except (OverflowError, InvalidOperation) as exc:
        raise ValueError("Monetary value is outside the supported range.") from exc


def calculate_total(quantity: Any, unit_price: Any) -> float:
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("Quantity must be a positive integer.")
    price = _money(unit_price)
    # Avoid Decimal context rounding before checking the wire representation.
    with localcontext() as ctx:
        ctx.prec = max(28, len(price.as_tuple().digits) + len(str(quantity)) + 2)
        total = price * quantity
    try:
        result = float(total)
        if not math.isfinite(result) or Decimal(str(result)) != total:
            raise ValueError(
                "Order total cannot be represented exactly by the existing API."
            )
    except (OverflowError, InvalidOperation) as exc:
        raise ValueError("Order total is outside the supported range.") from exc
    return result


def approved_order_arguments(proposal: Any) -> dict[str, Any]:
    """Convert a versioned, internally consistent proposal to tool arguments."""
    if (
        not isinstance(proposal, dict)
        or type(proposal.get("pricing_version")) is not int
        or proposal["pricing_version"] != PRICING_VERSION
    ):
        raise ValueError(
            "Legacy or unversioned purchase proposal requires manual review before resumption."
        )
    supplier_id = proposal.get("supplier_id")
    product_id = proposal.get("product_id")
    if not all(
        isinstance(value, str) and value.strip() for value in (supplier_id, product_id)
    ):
        raise ValueError("Purchase proposal identifiers are missing.")
    quantity = proposal.get("quantity")
    unit_price = proposal.get("unit_price")
    calculated = calculate_total(quantity, unit_price)
    if _money(proposal.get("amount")) != _money(unit_price):
        raise ValueError(
            "Purchase proposal unit price does not match the original amount."
        )
    if _money(proposal.get("total_amount")) != Decimal(str(calculated)):
        raise ValueError(
            "Purchase proposal total does not match quantity and unit price."
        )
    return {
        "supplier_id": supplier_id,
        "product_id": product_id,
        "quantity": quantity,
        "amount": calculated,
    }
