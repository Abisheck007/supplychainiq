from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class EvaluationRequest(BaseModel):

    evaluation_type: str = Field(
        ...,
        description=("answer | rag | agent | " "workflow | business"),
    )

    data: Dict[str, Any] = Field(default_factory=dict)

    trace_id: Optional[str] = None


class EvaluationResponse(BaseModel):

    success: bool

    evaluation_id: Optional[str] = None

    evaluation_type: str

    score: float

    passed: bool

    metrics: Dict[str, Any]

    quality_gate: Dict[str, Any]

    details: Dict[str, Any]


class FeedbackRequest(BaseModel):

    evaluation_id: str

    rating: int = Field(
        ...,
        ge=1,
        le=5,
    )

    comment: Optional[str] = None
