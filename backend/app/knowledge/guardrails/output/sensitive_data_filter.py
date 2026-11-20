import re
from typing import Any


class SensitiveDataFilter:
    """
    Detects and redacts credentials, tokens, connection strings,
    and other sensitive technical information.
    """

    PATTERNS = {
        "bearer_token": re.compile(
            r"Bearer\s+[A-Za-z0-9\-._~+/]+=*",
            re.IGNORECASE,
        ),
        "jwt": re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
        "api_key": re.compile(
            r"\b(?:api[_-]?key|apikey)\s*[:=]\s*[^\s,;]+",
            re.IGNORECASE,
        ),
        "secret_key": re.compile(
            r"\b(?:secret[_-]?key|secret)\s*[:=]\s*[^\s,;]+",
            re.IGNORECASE,
        ),
        "access_token": re.compile(
            r"\b(?:access[_-]?token|accessToken)\s*[:=]\s*[^\s,;]+",
            re.IGNORECASE,
        ),
        "password": re.compile(
            r"\b(?:password|passwd|pwd)\s*[:=]\s*[^\s,;]+",
            re.IGNORECASE,
        ),
        "mongo_uri": re.compile(
            r"mongodb(?:\+srv)?://[^\s\"']+",
            re.IGNORECASE,
        ),
        "connection_string": re.compile(
            r"\b(?:connection[_ ]?string)\s*[:=]\s*[^\n]+",
            re.IGNORECASE,
        ),
    }

    @classmethod
    def redact(
        cls,
        text: str,
    ) -> tuple[str, list[dict[str, Any]]]:

        redactions = []

        for data_type, pattern in cls.PATTERNS.items():

            def replace(match, current_type=data_type):

                redactions.append(
                    {
                        "type": current_type,
                        "value_redacted": True,
                    }
                )

                return f"[REDACTED_{current_type.upper()}]"

            text = pattern.sub(
                replace,
                text,
            )

        return text, redactions
