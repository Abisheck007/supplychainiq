from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass
class ToolDefinition:
    """
    Definition of a SupplyChainIQ tool.
    """

    name: str
    description: str
    function: Callable[..., Any]

    required_arguments: List[str] = field(default_factory=list)

    allowed_roles: List[str] = field(default_factory=lambda: ["admin"])

    read_only: bool = True

    metadata: Dict[str, Any] = field(default_factory=dict)

    def validate_arguments(
        self,
        arguments: Dict[str, Any],
    ) -> Optional[str]:
        """
        Validate required tool arguments.

        Returns:
            None if valid.
            Error message if invalid.
        """

        arguments = arguments or {}

        missing = [
            argument
            for argument in self.required_arguments
            if argument not in arguments
            or arguments[argument] is None
            or arguments[argument] == ""
        ]

        if missing:
            return "Missing required arguments: " + ", ".join(missing)

        return None
