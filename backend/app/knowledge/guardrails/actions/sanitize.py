from app.schemas.guardrails import (
    GuardrailAction,
    GuardrailResult,
    GuardrailType,
)


def sanitize(
    *,
    guardrail_type: GuardrailType,
    check: str,
    original: str,
    sanitized: str,
) -> GuardrailResult:

    return GuardrailResult(
        allowed=True,
        action=GuardrailAction.SANITIZE,
        guardrail_type=guardrail_type,
        check=check,
        sanitized_value=sanitized,
        metadata={
            "original_length": len(original),
            "sanitized_length": len(sanitized),
        },
    )
