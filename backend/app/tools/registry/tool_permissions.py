from typing import Optional

from app.tools.registry.tool_schema import ToolDefinition


def check_tool_permission(
    tool: ToolDefinition,
    role: str,
) -> Optional[str]:
    """
    Check whether a role is allowed to execute a tool.

    Returns:
        None if allowed.
        Error message if denied.
    """

    if role not in tool.allowed_roles:
        return f"Role '{role}' is not allowed to execute " f"tool '{tool.name}'"

    return None
