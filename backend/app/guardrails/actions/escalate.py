from app.schemas.guardrails import (
    GuardrailAction,
    GuardrailResult,
    GuardrailType,
)


def escalate(
    *,
    guardrail_type: GuardrailType,
    check: str,
    reason: str,
) -> GuardrailResult:

    return GuardrailResult(
        allowed=False,
        action=GuardrailAction.ESCALATE,
        guardrail_type=guardrail_type,
        check=check,
        reason=reason,
    )
