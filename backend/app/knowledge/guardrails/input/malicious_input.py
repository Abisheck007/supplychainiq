from app.guardrails.detectors.malicious_input import (
    detect_malicious_input,
)


def check_malicious_input(
    text: str,
) -> tuple[bool, str | None]:

    return detect_malicious_input(text)
