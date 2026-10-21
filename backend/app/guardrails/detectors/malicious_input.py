import re

MALICIOUS_PATTERNS = [
    r"<script\b",
    r"javascript:",
    r"onerror\s*=",
    r"onload\s*=",
    r"\.\./\.\./",
    r"\bunion\s+select\b",
    r"\bdrop\s+table\b",
]


def detect_malicious_input(
    text: str,
) -> tuple[bool, str | None]:

    for pattern in MALICIOUS_PATTERNS:

        if re.search(
            pattern,
            text,
            re.IGNORECASE,
        ):
            return (
                True,
                f"Potentially malicious input detected: {pattern}",
            )

    return False, None
