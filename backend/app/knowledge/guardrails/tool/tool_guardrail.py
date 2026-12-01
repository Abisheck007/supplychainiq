"""Compatibility import: the primary guardrail owns all execution policy."""

from app.guardrails.tool.tool_guardrail import run_tool_guardrail

__all__ = ["run_tool_guardrail"]
