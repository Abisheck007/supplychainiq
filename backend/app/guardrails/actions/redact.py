from app.schemas.guardrails import (
    GuardrailAction,
    GuardrailResult,
    GuardrailType,
)


def redact(
    *,
    guardrail_type: GuardrailType,
    check: str,
    redacted_value: str,
    reason: str,
) -> GuardrailResult:

    return GuardrailResult(
        allowed=True,
        action=GuardrailAction.REDACT,
        guardrail_type=guardrail_type,
        check=check,
        reason=reason,
        sanitized_value=redacted_value,
    )
