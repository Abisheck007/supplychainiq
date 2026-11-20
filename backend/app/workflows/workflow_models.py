from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    APPROVED = "approved"
    COMPLETED = "completed"
    REJECTED = "rejected"
    FAILED = "failed"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class WorkflowStep(BaseModel):
    step_id: str
    agent_name: str
    status: StepStatus = StepStatus.PENDING
    input: dict[str, Any] = Field(default_factory=dict)
    output: Optional[dict[str, Any]] = None
    error: Optional[str] = None


class WorkflowExecution(BaseModel):
    workflow_id: str
    workflow_name: str
    tenant_id: str
    user_id: str
    status: WorkflowStatus
    trace_id: Optional[str] = None
    steps: list[WorkflowStep] = Field(default_factory=list)

    approval_id: Optional[str] = None
    approval_status: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[Any] = None
    rejected_by: Optional[str] = None
    rejected_at: Optional[Any] = None

    purchase_order: Optional[dict[str, Any]] = None
    purchase_order_id: Optional[str] = None
    completed_at: Optional[Any] = None
    execution_error: Optional[str] = None
