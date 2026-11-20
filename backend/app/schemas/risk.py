from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

RiskSeverity = Literal["low", "medium", "high", "critical"]

RiskCategory = Literal[
    "inventory",
    "supplier",
    "procurement",
    "logistics",
    "operational",
]


class RiskItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    category: RiskCategory
    title: str
    description: str
    resource_type: str
    resource_id: str | None = None

    probability: int = Field(ge=1, le=5)
    impact: int = Field(ge=1, le=5)
    risk_score: int = Field(ge=1, le=25)
    severity: RiskSeverity

    evidence: dict[str, Any] = Field(default_factory=dict)
    recommendations: list[str] = Field(default_factory=list)


class RiskAssessmentResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    assessment_id: str
    tenant_id: str
    total_risks: int
    severity_summary: dict[str, int]
    category_summary: dict[str, int]
    source_summary: dict[str, int] = Field(default_factory=dict)
    risks: list[RiskItem]
    created_at: datetime


class RiskAssessmentListResponse(BaseModel):
    success: bool
    count: int
    assessments: list[RiskAssessmentResponse]


class RiskScenarioCreateRequest(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    description: str = Field(min_length=5, max_length=1000)

    category: RiskCategory
    resource_type: str = Field(min_length=1, max_length=100)
    resource_id: str | None = None

    probability: int = Field(ge=1, le=5)
    impact: int = Field(ge=1, le=5)

    assumptions: dict[str, Any] = Field(default_factory=dict)


class RiskScenarioResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    scenario_id: str
    tenant_id: str
    name: str
    description: str
    category: str
    resource_type: str
    resource_id: str | None = None

    probability: int
    impact: int
    risk_score: int
    severity: RiskSeverity

    assumptions: dict[str, Any] = Field(default_factory=dict)
    recommendations: list[str] = Field(default_factory=list)
    created_at: datetime


class RiskSummaryResponse(BaseModel):
    total_risks: int
    severity_summary: dict[str, int]
    category_summary: dict[str, int]
