from typing import Any

from app.governance.authorization import AuthorizationService


class ToolPermissionChecker:
    """
    Determines whether a user/agent has permission to invoke
    a specific SupplyChainIQ tool.
    """

    TOOL_PERMISSIONS = {
        # Read operations
        "get_inventory": {
            "permission": "inventory.read",
            "action": "read",
        },
        "get_supplier": {
            "permission": "supplier.read",
            "action": "read",
        },
        "get_shipment": {
            "permission": "logistics.read",
            "action": "read",
        },
        # Write operations
        "create_purchase_order": {
            "permission": "procurement.write",
            "action": "write",
        },
        "adjust_inventory": {
            "permission": "inventory.write",
            "action": "write",
        },
        "update_supplier": {
            "permission": "supplier.write",
            "action": "write",
        },
        "cancel_purchase_order": {
            "permission": "procurement.write",
            "action": "destructive",
        },
    }

    @classmethod
    def check(
        cls,
        tool: Any = None,
        user: dict[str, Any] | None = None,
        tool_name: str | None = None,
    ) -> dict[str, Any]:

        user = user or {}

        # Support both ToolDefinition and tool-name callers.
        if tool is not None:
            resolved_tool_name = (
                tool if isinstance(tool, str) else getattr(tool, "name", None)
            )
        else:
            resolved_tool_name = tool_name

        permission = cls.TOOL_PERMISSIONS.get(resolved_tool_name)

        if permission is None:
            return {
                "allowed": False,
                "reason": (f"Unknown or unregistered tool: {resolved_tool_name}"),
                "action": "block",
            }

        permission_name = permission["permission"]

        if not AuthorizationService.has_permission(
            user=user,
            permission=permission_name,
        ):
            return {
                "allowed": False,
                "reason": (
                    f"Role '{user.get('role')}' does not have permission "
                    f"to execute '{resolved_tool_name}'."
                ),
                "action": "block",
            }

        return {
            "allowed": True,
            "reason": None,
            "action": "allow",
            "tool_action": permission["action"],
        }
