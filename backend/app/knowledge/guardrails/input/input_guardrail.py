from app.guardrails.guardrail_engine import (
    guardrail_engine,
)

from app.schemas.guardrails import GuardrailResult


async def run_input_guardrail(
    text: str,
    *,
    user_id: str | None = None,
    tenant_id: str | None = None,
) -> tuple[str, list[GuardrailResult]]:
    """
    Execute the centralized input guardrail pipeline.

    OpenTelemetry instrumentation is handled by
    GuardrailEngine.validate_input().
    """

    return await guardrail_engine.validate_input(
        text,
        user_id=user_id,
        tenant_id=tenant_id,
    )
