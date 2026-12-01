from typing import Any

from app.services.purchase_order_service import PurchaseOrderService
from app.tools.registry.tool_registry import tool_registry
from app.tools.registry.tool_schema import ToolDefinition


async def create_purchase_order(
    supplier_id: str,
    product_id: str,
    quantity: int,
    amount: float,
    tenant_id: str,
    idempotency_key: str,
) -> dict[str, Any]:
    """Create a tenant-scoped purchase order; amount is the total in INR."""
    return await PurchaseOrderService.create_purchase_order(
        tenant_id=tenant_id,
        supplier_id=supplier_id,
        product_id=product_id,
        quantity=quantity,
        amount=amount,
        idempotency_key=idempotency_key,
    )


def register_procurement_tools() -> None:
    if tool_registry.exists("create_purchase_order"):
        return

    tool_registry.register(
        ToolDefinition(
            name="create_purchase_order",
            description=(
                "Create a purchase order for a supplier and product "
                "within the authenticated tenant. Amount is the total order value in INR, not unit price."
            ),
            function=create_purchase_order,
            required_arguments=[
                "supplier_id",
                "product_id",
                "quantity",
                "amount",
            ],
            allowed_roles=[
                "admin",
                "procurement_manager",
            ],
            read_only=False,
            metadata={"category": "procurement"},
        )
    )
