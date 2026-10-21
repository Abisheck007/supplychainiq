from abc import ABC, abstractmethod
from typing import Any, Dict

from app.agents.base.agent_context import AgentContext
from app.agents.base.agent_result import AgentResult
from app.tools.registry.tool_executor import ToolExecutor


class BaseAgent(ABC):
    """
    Base class for all SupplyChainIQ agents.
    """

    name: str = "base_agent"

    description: str = ""

    def __init__(self) -> None:
        self.tool_executor = ToolExecutor()

    @abstractmethod
    async def run(
        self,
        task: str,
        context: AgentContext,
    ) -> AgentResult:
        """
        Execute the agent's task.
        """
        raise NotImplementedError

    async def execute_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        context: AgentContext,
    ) -> Any:
        """
        Execute a registered tool through the existing
        ToolExecutor.

        Agents must never directly call business services
        or MongoDB.
        """

        return await self.tool_executor.execute(
            tool_name=tool_name,
            arguments=arguments,
            user=context.user,
        )

    def success(
        self,
        message: str,
        result: Any = None,
        context: AgentContext | None = None,
        tool_calls: list[Dict[str, Any]] | None = None,
    ) -> AgentResult:
        """
        Create a successful agent result.
        """

        return AgentResult(
            success=True,
            agent_name=self.name,
            message=message,
            result=result,
            trace_id=context.trace_id if context else None,
            tool_calls=tool_calls or [],
        )

    def failure(
        self,
        message: str,
        error: str,
        context: AgentContext | None = None,
    ) -> AgentResult:
        """
        Create a failed agent result.
        """

        return AgentResult(
            success=False,
            agent_name=self.name,
            message=message,
            error=error,
            trace_id=context.trace_id if context else None,
        )
