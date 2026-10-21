from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class LLMUsageRequest(BaseModel):

    model_name: str

    input_tokens: int = Field(
        default=0,
        ge=0,
    )

    output_tokens: int = Field(
        default=0,
        ge=0,
    )

    cached_tokens: int = Field(
        default=0,
        ge=0,
    )

    trace_id: Optional[str] = None


class ToolUsageRequest(BaseModel):

    tool_name: str

    quantity: int = Field(
        default=1,
        ge=1,
    )

    trace_id: Optional[str] = None


class EmbeddingUsageRequest(BaseModel):

    model_name: str

    tokens: int = Field(
        default=0,
        ge=0,
    )

    trace_id: Optional[str] = None


class WorkflowCostRequest(BaseModel):

    components: List[Dict[str, Any]]

    trace_id: Optional[str] = None


class InfrastructureCostRequest(BaseModel):

    compute_seconds: float = Field(
        default=0.0,
        ge=0.0,
    )

    compute_rate_per_hour: float = Field(
        default=0.0,
        ge=0.0,
    )

    storage_gb_hours: float = Field(
        default=0.0,
        ge=0.0,
    )

    storage_rate_per_gb_hour: float = Field(
        default=0.0,
        ge=0.0,
    )

    trace_id: Optional[str] = None


class BudgetRequest(BaseModel):

    estimated_cost: float = Field(
        ...,
        ge=0.0,
    )

    budget: float = Field(
        ...,
        ge=0.0,
    )


class CostRecordRequest(BaseModel):

    cost_type: str

    cost_data: Dict[str, Any]

    trace_id: Optional[str] = None
