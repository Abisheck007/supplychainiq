from typing import Any

from pydantic import BaseModel, Field


class PolicyCheckRequest(BaseModel):

    action: str

    resource: str | None = None

    amount: float | None = Field(
        default=None,
        ge=0,
    )

    metadata: dict[str, Any] = Field(default_factory=dict)


class ApprovalCreateRequest(BaseModel):

    action: str

    resource: str | None = None

    reason: str

    payload: dict[str, Any] = Field(default_factory=dict)

    required_role: str = "admin"

    trace_id: str | None = None


class ApprovalDecisionRequest(BaseModel):

    comment: str | None = None
