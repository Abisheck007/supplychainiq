from typing import Any, Dict

from app.services.inventory_service import InventoryService
from app.tools.registry.tool_registry import tool_registry
from app.tools.registry.tool_schema import ToolDefinition

inventory_service = InventoryService()


async def get_inventory(
    product_id: str,
    tenant_id: str,
) -> Dict[str, Any]:
    """
    Retrieve current inventory information
    for a product from the inventory database.
    """

    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("Authenticated tenant context is required.")
    inventory = await inventory_service.get_inventory(
        product_id=product_id,
        tenant_id=tenant_id,
    )

    if inventory is None:
        return {
            "product_id": product_id,
            "found": False,
            "quantity": 0,
            "warehouse": None,
            "status": "not_found",
        }

    return {
        "product_id": inventory.get("product_id"),
        "found": True,
        "quantity": inventory.get(
            "quantity",
            inventory.get("available_quantity", 0),
        ),
        "warehouse": inventory.get(
            "warehouse",
            inventory.get("warehouse_id"),
        ),
        "status": inventory.get(
            "status",
            "unknown",
        ),
    }


def register_inventory_tools() -> None:
    """
    Register inventory tools.
    """

    if tool_registry.exists("get_inventory"):
        return

    tool_registry.register(
        ToolDefinition(
            name="get_inventory",
            description=(
                "Retrieve current inventory information "
                "for a product from the inventory database."
            ),
            function=get_inventory,
            required_arguments=["product_id"],
            allowed_roles=[
                "admin",
                "planner",
                "inventory_manager",
            ],
            read_only=True,
            metadata={
                "domain": "inventory",
                "operation": "read",
                "data_source": "mongodb",
            },
        )
    )
