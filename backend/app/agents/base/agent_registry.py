from typing import Dict, List, Optional

from app.agents.base.base_agent import BaseAgent


class AgentRegistry:
    """
    Central registry for all SupplyChainIQ agents.
    """

    def __init__(self) -> None:
        self._agents: Dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        """
        Register an agent.
        """

        if agent.name in self._agents:
            raise ValueError(f"Agent already registered: {agent.name}")

        self._agents[agent.name] = agent

    def get(self, agent_name: str) -> Optional[BaseAgent]:
        """
        Retrieve an agent by name.
        """

        return self._agents.get(agent_name)

    def exists(self, agent_name: str) -> bool:
        """
        Check whether an agent exists.
        """

        return agent_name in self._agents

    def list_agents(self) -> List[BaseAgent]:
        """
        Return all registered agents.
        """

        return list(self._agents.values())

    def clear(self) -> None:
        """
        Clear the registry.
        """

        self._agents.clear()


agent_registry = AgentRegistry()
