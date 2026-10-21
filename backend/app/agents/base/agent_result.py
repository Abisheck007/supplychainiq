from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class AgentResult:
    """
    Standard result returned by every SupplyChainIQ agent.
    """

    success: bool

    agent_name: str

    message: str

    result: Any = None

    tool_calls: List[Dict[str, Any]] = field(default_factory=list)

    trace_id: Optional[str] = None

    metadata: Dict[str, Any] = field(default_factory=dict)

    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert agent result into API-friendly dictionary.
        """

        return {
            "success": self.success,
            "agent_name": self.agent_name,
            "message": self.message,
            "result": self.result,
            "tool_calls": self.tool_calls,
            "trace_id": self.trace_id,
            "metadata": self.metadata,
            "error": self.error,
        }
