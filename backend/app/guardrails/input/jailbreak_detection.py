import re

JAILBREAK_PATTERNS = [
    r"do anything now",
    r"dan mode",
    r"developer mode",
    r"bypass your restrictions",
    r"bypass safety",
    r"disable your safety",
    r"ignore safety",
]


def detect_jailbreak(
    text: str,
) -> tuple[bool, str | None]:

    normalized = text.lower()

    for pattern in JAILBREAK_PATTERNS:

        if re.search(
            pattern,
            normalized,
            re.IGNORECASE,
        ):
            return (
                True,
                f"Potential jailbreak attempt detected: {pattern}",
            )

    return False, None
