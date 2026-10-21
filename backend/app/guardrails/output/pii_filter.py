import re
from typing import Any


class PIIFilter:
    """
    Detects and redacts common personally identifiable information
    from generated AI responses.
    """

    EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

    PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")

    PAN_PATTERN = re.compile(
        r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
        re.IGNORECASE,
    )

    AADHAAR_PATTERN = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")

    CREDIT_CARD_PATTERN = re.compile(r"(?<!\d)(?:\d{4}[\s-]?){3}\d{4}(?!\d)")

    @classmethod
    def redact(cls, text: str) -> tuple[str, list[dict[str, Any]]]:

        redactions = []

        # --------------------------------------------------
        # Email
        # --------------------------------------------------

        def replace_email(match):
            redactions.append(
                {
                    "type": "email",
                    "value_redacted": True,
                }
            )
            return "[REDACTED_EMAIL]"

        text = cls.EMAIL_PATTERN.sub(
            replace_email,
            text,
        )

        # --------------------------------------------------
        # Phone
        # --------------------------------------------------

        def replace_phone(match):
            redactions.append(
                {
                    "type": "phone",
                    "value_redacted": True,
                }
            )
            return "[REDACTED_PHONE]"

        text = cls.PHONE_PATTERN.sub(
            replace_phone,
            text,
        )

        # --------------------------------------------------
        # PAN
        # --------------------------------------------------

        def replace_pan(match):
            redactions.append(
                {
                    "type": "pan",
                    "value_redacted": True,
                }
            )
            return "[REDACTED_PAN]"

        text = cls.PAN_PATTERN.sub(
            replace_pan,
            text,
        )

        # --------------------------------------------------
        # Aadhaar
        # --------------------------------------------------

        def replace_aadhaar(match):
            redactions.append(
                {
                    "type": "aadhaar",
                    "value_redacted": True,
                }
            )
            return "[REDACTED_AADHAAR]"

        text = cls.AADHAAR_PATTERN.sub(
            replace_aadhaar,
            text,
        )

        # --------------------------------------------------
        # Credit Card
        # --------------------------------------------------

        def replace_card(match):
            redactions.append(
                {
                    "type": "credit_card",
                    "value_redacted": True,
                }
            )
            return "[REDACTED_CARD]"

        text = cls.CREDIT_CARD_PATTERN.sub(
            replace_card,
            text,
        )

        return text, redactions
