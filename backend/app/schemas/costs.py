"""SupplyChainIQ cost API request schemas (Pydantic >= 2)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator


class CostContext(BaseModel):
    # Trace IDs are accepted for compatibility but the server obtains trusted
    # trace context from OpenTelemetry, rather than accepting client trace IDs.
    trace_id: Optional[str] = Field(default=None, max_length=128)
    workflow_id: Optional[str] = Field(default=None, min_length=1, max_length=128)
    # Retrying with the same key must not create a second cost event.
    idempotency_key: Optional[str] = Field(default=None, min_length=1, max_length=128)


class LLMUsageRequest(CostContext):
    model_name: str = Field(min_length=1, max_length=128)
    # input_tokens INCLUDES cached_tokens (provider-style convention).
    input_tokens: int = Field(default=0, ge=0, strict=True)
    output_tokens: int = Field(default=0, ge=0, strict=True)
    cached_tokens: int = Field(default=0, ge=0, strict=True)

    @model_validator(mode="after")
    def verify_cached_tokens(self):
        if self.cached_tokens > self.input_tokens:
            raise ValueError("cached_tokens cannot exceed input_tokens")
        return self


class ToolUsageRequest(CostContext):
    tool_name: str = Field(min_length=1, max_length=128)
    quantity: int = Field(default=1, ge=1, strict=True)


class EmbeddingUsageRequest(CostContext):
    model_name: str = Field(min_length=1, max_length=128)
    tokens: int = Field(default=0, ge=0, strict=True)


class WorkflowCostComponent(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    type: str = Field(min_length=1, max_length=128)
    cost: float = Field(ge=0.0, allow_inf_nan=False)


class WorkflowCostRequest(CostContext):
    components: List[WorkflowCostComponent] = Field(min_length=1)


class InfrastructureCostRequest(CostContext):
    compute_seconds: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)
    compute_rate_per_hour: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)
    storage_gb_hours: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)
    storage_rate_per_gb_hour: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)


class BudgetRequest(BaseModel):
    estimated_cost: float = Field(ge=0.0, allow_inf_nan=False)
    budget: float = Field(ge=0.0, allow_inf_nan=False)


class ModelCandidate(BaseModel):
    # Either 'model' or 'model_name' is accepted for compatibility.
    model: Optional[str] = Field(default=None, min_length=1, max_length=128)
    model_name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    estimated_cost: float = Field(ge=0.0, allow_inf_nan=False)

    @model_validator(mode="after")
    def needs_model_name(self):
        if not (self.model or self.model_name):
            raise ValueError("model or model_name is required")
        return self


class OptimizeCostRequest(BaseModel):
    candidates: List[ModelCandidate] = Field(min_length=1)
    max_cost: Optional[float] = Field(default=None, ge=0.0, allow_inf_nan=False)


class CostRecordRequest(CostContext):
    cost_type: str = Field(min_length=1, max_length=128)
    # For a generic record include a finite, nonnegative 'amount_usd' or
    # 'total_cost'. Additional details are still retained unchanged.
    cost_data: Dict[str, Any] = Field(min_length=1)
