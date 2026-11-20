from typing import Any

from pydantic import BaseModel, Field


class CopilotChatRequest(BaseModel):
    """Request sent by the frontend Copilot chat."""

    message: str = Field(
        ...,
        min_length=2,
        max_length=2000,
        description="Natural-language message from the user.",
    )


class CopilotChatResponse(BaseModel):
    """Standard response returned by SupplyChainIQ Copilot."""

    success: bool

    message: str

    agent_name: str | None = None

    trace_id: str | None = None

    data: Any = None

    tool_calls: list[dict[str, Any]] = Field(default_factory=list)

    error: str | None = None


class CopilotCapability(BaseModel):
    """An agent capability exposed to the frontend."""

    agent_name: str

    description: str

    available: bool


class CopilotCapabilitiesResponse(BaseModel):
    """List of agents currently available to Copilot."""

    success: bool = True

    agents: list[CopilotCapability] = Field(default_factory=list)
