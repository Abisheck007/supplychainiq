from app.guardrails.detectors.injection_detector import (
    detect_prompt_injection,
)


def check_prompt_injection(
    text: str,
) -> tuple[bool, str | None]:

    return detect_prompt_injection(text)
