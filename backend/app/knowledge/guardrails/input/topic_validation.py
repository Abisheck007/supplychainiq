from app.schemas.guardrails import (
    GuardrailAction,
    GuardrailResult,
    GuardrailType,
)


def validate_topic(text: str) -> GuardrailResult:

    return GuardrailResult(
        allowed=True,
        action=GuardrailAction.ALLOW,
        guardrail_type=GuardrailType.INPUT,
        check="topic_validation",
        reason=None,
    )
