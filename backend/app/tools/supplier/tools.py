
from typing import Any, Dict

from app.services.supplier_service import SupplierService
from app.tools.registry.tool_registry import tool_registry
from app.tools.registry.tool_schema import ToolDefinition

supplier_service = SupplierService()


async def get_supplier(
    supplier_id: str,
    tenant_id: str,
) -> Dict[str, Any]:
    """Retrieve a supplier belonging to the authenticated tenant."""
    if not supplier_id:
        raise ValueError("supplier_id is required.")

    if not tenant_id:
        raise ValueError("Authenticated tenant context is required.")

    supplier = await supplier_service.get_supplier(
        supplier_id=supplier_id,
        tenant_id=tenant_id,
    )

    if not supplier:
        return {
            "found": False,
            "supplier_id": supplier_id,
        }

    return {
        "found": True,
        **supplier,
    }


def register_supplier_tools() -> None:
    if tool_registry.exists("get_supplier"):
        return

    tool_registry.register(
        ToolDefinition(
            name="get_supplier",
            description=(
                "Retrieve supplier information within the "
                "authenticated tenant."
            ),
            function=get_supplier,
            required_arguments=["supplier_id"],
            allowed_roles=[
                "admin",
                "supplier_manager",
                "procurement_manager",
                "analyst",
            ],
            read_only=True,
            metadata={
                "domain": "suppliers",
                "operation": "read",
                "data_source": "mongodb",
            },
        )
    )
