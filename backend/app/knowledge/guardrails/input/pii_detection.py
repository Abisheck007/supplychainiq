from app.guardrails.detectors.pii_detector import detect_pii


def check_input_pii(
    text: str,
) -> tuple[bool, list[str]]:

    return detect_pii(text)
