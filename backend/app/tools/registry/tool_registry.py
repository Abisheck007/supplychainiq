from typing import Dict, List, Optional

from app.tools.registry.tool_schema import ToolDefinition


class ToolRegistry:
    """
    Central registry for all SupplyChainIQ tools.
    """

    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        """
        Register a tool.
        """

        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")

        self._tools[tool.name] = tool

    def get(self, tool_name: str) -> Optional[ToolDefinition]:
        """
        Get a registered tool.
        """

        return self._tools.get(tool_name)

    def exists(self, tool_name: str) -> bool:
        """
        Check whether a tool exists.
        """

        return tool_name in self._tools

    def list_tools(self) -> List[ToolDefinition]:
        """
        Return all registered tools.
        """

        return list(self._tools.values())

    def clear(self) -> None:
        """
        Clear registry.

        Mainly useful for tests.
        """

        self._tools.clear()


# Global registry instance
tool_registry = ToolRegistry()
