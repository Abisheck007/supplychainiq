from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class AgentContext:
    """
    Runtime context shared with an agent.

    The context carries:
    - authenticated user information
    - distributed tracing information
    - request correlation information
    - planner-generated structured arguments
    - request metadata
    """

    # ---------------------------------------------------------
    # Authentication / User
    # ---------------------------------------------------------

    user: Dict[str, Any] = field(default_factory=dict)

    # ---------------------------------------------------------
    # Observability / Tracing
    # ---------------------------------------------------------

    trace_id: Optional[str] = None

    request_id: Optional[str] = None

    # ---------------------------------------------------------
    # Structured planner arguments
    # ---------------------------------------------------------

    arguments: Dict[str, Any] = field(default_factory=dict)

    # ---------------------------------------------------------
    # Additional request metadata
    # ---------------------------------------------------------

    metadata: Dict[str, Any] = field(default_factory=dict)

    # ---------------------------------------------------------
    # User helpers
    # ---------------------------------------------------------

    def get_user_id(self) -> Optional[str]:
        """
        Return the authenticated user ID.
        """

        return self.user.get("user_id") or self.user.get("id")

    def get_role(self) -> Optional[str]:
        """
        Return the authenticated user's role.
        """

        return self.user.get("role")
