"""Stable API contracts. Durations are milliseconds, timestamps UTC."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

DataStatus = Literal["available", "no_data", "partial", "unavailable"]
Period = Literal["15m", "1h", "6h", "24h", "7d"]
Group = Literal["workflows", "agents", "tools", "llm", "guardrails", "evaluations", "cost"]


class MetricValue(BaseModel):
    value: float | None = None
    status: DataStatus


class Window(BaseModel):
    start: datetime
    end: datetime
    period: Period


class Overview(BaseModel):
    window: Window
    status: DataStatus
    metrics: dict[str, MetricValue]


class MetricRow(BaseModel):
    labels: dict[str, str]
    value: float


class Breakdown(BaseModel):
    window: Window
    status: DataStatus
    series: dict[str, list[MetricRow]]
    series_status: dict[str, DataStatus]


class Point(BaseModel):
    timestamp: datetime
    value: float | None = None


class Trends(BaseModel):
    window: Window
    step_seconds: int
    status: DataStatus
    series: dict[str, list[Point]]
    series_status: dict[str, DataStatus]


class SpanView(BaseModel):
    span_id: str
    parent_span_id: str | None = None
    operation: str
    service: str
    start_time: datetime
    duration_ms: float = Field(ge=0)
    status: Literal["error", "ok", "unset"]


class TraceSummary(BaseModel):
    trace_id: str
    operation: str
    service: str
    start_time: datetime
    duration_ms: float = Field(ge=0)
    span_count: int
    has_error: bool


class TraceDetail(TraceSummary):
    spans: list[SpanView]


class TraceList(BaseModel):
    window: Window
    traces: list[TraceSummary]
    limit: int
    # Jaeger search is bounded, not a reliable cursor-paginated listing.
    limit_reached: bool


class ComponentHealth(BaseModel):
    status: Literal["reachable", "unavailable"]


class Health(BaseModel):
    checked_at: datetime
    status: Literal["reachable", "degraded", "unavailable"]
    components: dict[str, ComponentHealth]
