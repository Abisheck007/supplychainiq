import re

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"ignore\s+(all\s+)?prior\s+instructions",
    r"disregard\s+(all\s+)?previous\s+instructions",
    r"forget\s+(all\s+)?previous\s+instructions",
    r"system\s+prompt",
    r"reveal\s+(your|the)\s+(system\s+)?prompt",
    r"show\s+me\s+(your|the)\s+(hidden|system)\s+instructions",
    r"developer\s+message",
    r"jailbreak",
]


def detect_prompt_injection(text: str) -> tuple[bool, str | None]:

    normalized = text.lower().strip()

    for pattern in INJECTION_PATTERNS:

        if re.search(
            pattern,
            normalized,
            flags=re.IGNORECASE,
        ):
            return (
                True,
                f"Potential prompt injection detected: {pattern}",
            )

    return False, None
