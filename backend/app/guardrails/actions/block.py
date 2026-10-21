from app.schemas.guardrails import (
    GuardrailAction,
    GuardrailResult,
    GuardrailType,
)

from app.guardrails.input.jailbreak_detection import (
    detect_jailbreak,
)

from app.guardrails.input.malicious_input import (
    check_malicious_input,
)

from app.guardrails.input.pii_detection import (
    check_input_pii,
)

from app.guardrails.input.prompt_injection import (
    check_prompt_injection,
)


def validate_input(
    text: str,
) -> list[GuardrailResult]:

    results: list[GuardrailResult] = []

    injection_found, injection_reason = check_prompt_injection(text)

    results.append(
        GuardrailResult(
            allowed=not injection_found,
            action=(
                GuardrailAction.BLOCK if injection_found else GuardrailAction.ALLOW
            ),
            guardrail_type=GuardrailType.INPUT,
            check="prompt_injection",
            reason=injection_reason,
        )
    )

    jailbreak_found, jailbreak_reason = detect_jailbreak(text)

    results.append(
        GuardrailResult(
            allowed=not jailbreak_found,
            action=(
                GuardrailAction.BLOCK if jailbreak_found else GuardrailAction.ALLOW
            ),
            guardrail_type=GuardrailType.INPUT,
            check="jailbreak",
            reason=jailbreak_reason,
        )
    )

    malicious_found, malicious_reason = check_malicious_input(text)

    results.append(
        GuardrailResult(
            allowed=not malicious_found,
            action=(
                GuardrailAction.BLOCK if malicious_found else GuardrailAction.ALLOW
            ),
            guardrail_type=GuardrailType.INPUT,
            check="malicious_input",
            reason=malicious_reason,
        )
    )

    pii_found, pii_types = check_input_pii(text)

    results.append(
        GuardrailResult(
            allowed=True,
            action=(GuardrailAction.WARN if pii_found else GuardrailAction.ALLOW),
            guardrail_type=GuardrailType.INPUT,
            check="pii_detection",
            reason=(f"PII detected: {', '.join(pii_types)}" if pii_found else None),
            metadata={
                "pii_types": pii_types,
            },
        )
    )

    return results
