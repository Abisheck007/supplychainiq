from typing import Any

from app.tools.registry.tool_schema import ToolDefinition


class ToolPermissionChecker:
    """
    Centralized permission checker for tool execution.

    The ToolDefinition is the single source of truth for
    role-based tool permissions.
    """

    @staticmethod
    def check(
        tool: ToolDefinition,
        user: dict[str, Any],
    ) -> dict[str, Any]:
        role = user.get("role")

        if not role:
            return {
                "allowed": False,
                "reason": "User role is missing.",
                "action": "block",
            }

        if role not in tool.allowed_roles:
            return {
                "allowed": False,
                "reason": (
                    f"Role '{role}' does not have permission "
                    f"to execute '{tool.name}'."
                ),
                "action": "block",
            }

        return {
            "allowed": True,
            "reason": None,
            "action": "allow",
        }
