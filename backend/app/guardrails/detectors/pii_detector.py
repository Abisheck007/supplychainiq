import re

EMAIL_PATTERN = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    re.IGNORECASE,
)

PHONE_PATTERN = re.compile(r"\b(?:\+91[-\s]?)?[6-9]\d{9}\b")

AADHAAR_PATTERN = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")

PAN_PATTERN = re.compile(
    r"\b[A-Z]{5}\d{4}[A-Z]\b",
    re.IGNORECASE,
)


def detect_pii(
    text: str,
) -> tuple[bool, list[str]]:

    detected: list[str] = []

    if EMAIL_PATTERN.search(text):
        detected.append("email")

    if PHONE_PATTERN.search(text):
        detected.append("phone")

    if AADHAAR_PATTERN.search(text):
        detected.append("aadhaar")

    if PAN_PATTERN.search(text):
        detected.append("pan")

    return bool(detected), detected
