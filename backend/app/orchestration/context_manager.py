from typing import Any, Dict
from uuid import uuid4


class OrchestrationContext:
    """
    Stores state shared across one orchestration request.
    """

    def __init__(
        self,
        task: str,
        user: Dict[str, Any] | None = None,
        metadata: Dict[str, Any] | None = None,
    ):

        self.trace_id = str(uuid4())

        self.task = task

        self.user = user or {}

        self.metadata = dict(metadata or {})

        self.plan: Dict[str, Any] = {}

        self.agent_name: str | None = None

        self.agent_result: Any = None

        self.tool_calls: list[Dict[str, Any]] = []

    def set_plan(
        self,
        plan: Dict[str, Any],
    ) -> None:

        self.plan = plan

        self.agent_name = plan.get("agent_name")

    def set_result(
        self,
        result: Any,
    ) -> None:

        self.agent_result = result

    def add_tool_call(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> None:

        self.tool_calls.append(
            {
                "tool_name": tool_name,
                "arguments": arguments,
            }
        )

    def to_dict(self) -> Dict[str, Any]:

        return {
            "trace_id": self.trace_id,
            "task": self.task,
            "user": self.user,
            "metadata": self.metadata,
            "plan": self.plan,
            "agent_name": self.agent_name,
            "agent_result": self.agent_result,
            "tool_calls": self.tool_calls,
        }
