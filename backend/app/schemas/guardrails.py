from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class GuardrailType(str, Enum):
    INPUT = "input"
    TOOL = "tool"
    OUTPUT = "output"


class GuardrailAction(str, Enum):
    ALLOW = "allow"
    BLOCK = "block"
    SANITIZE = "sanitize"
    REDACT = "redact"
    WARN = "warn"
    ESCALATE = "escalate"


class GuardrailResult(BaseModel):
    allowed: bool
    action: GuardrailAction
    guardrail_type: GuardrailType
    check: str
    reason: str | None = None
    sanitized_value: Any | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ToolGuardrailRequest(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
