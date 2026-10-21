from typing import Any, Dict

from app.agents.base.agent_registry import agent_registry


class AgentRoutingError(Exception):
    """
    Raised when an agent cannot be routed.
    """

    pass


class AgentRouter:
    """
    Routes an execution plan to a registered agent.
    """

    def route(
        self,
        agent_name: str,
    ) -> Any:

        if not agent_name:
            raise AgentRoutingError("Agent name is required.")

        agent = agent_registry.get(agent_name)

        if agent is None:
            raise AgentRoutingError(f"Agent '{agent_name}' is not registered.")

        return agent

    def available_agents(self) -> list[str]:

        agents = agent_registry.list_agents()

        return [agent.name for agent in agents]


agent_router = AgentRouter()
