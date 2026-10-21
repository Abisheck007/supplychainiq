from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class AgentRunRequest(BaseModel):
    """
    Request for executing a SupplyChainIQ agent.
    """

    agent_name: str = Field(
        ...,
        description="Registered agent name.",
        examples=["inventory_agent"],
    )

    task: str = Field(
        ...,
        description="Natural-language task for the agent.",
        examples=["Check inventory for P1001"],
    )

    metadata: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Optional request metadata.",
    )


class OrchestrationRequest(BaseModel):
    """
    Request for autonomous SupplyChainIQ orchestration.

    The caller provides only the task.
    The planner determines the appropriate agent.
    """

    task: str = Field(
        ...,
        min_length=1,
        description="Natural-language task for the orchestrator.",
        examples=["Check the inventory for product SKU-1001."],
    )

    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Optional request metadata.",
    )
