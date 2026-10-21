from app.schemas.guardrails import (
    GuardrailAction,
    GuardrailResult,
    GuardrailType,
)


def warn(
    *,
    guardrail_type: GuardrailType,
    check: str,
    reason: str,
) -> GuardrailResult:

    return GuardrailResult(
        allowed=True,
        action=GuardrailAction.WARN,
        guardrail_type=guardrail_type,
        check=check,
        reason=reason,
    )
