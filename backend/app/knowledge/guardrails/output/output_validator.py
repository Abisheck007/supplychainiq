from typing import Any

from app.guardrails.output.pii_filter import PIIFilter
from app.guardrails.output.sensitive_data_filter import (
    SensitiveDataFilter,
)


class OutputValidationResult:
    """
    Internal result returned by the output validation pipeline.
    """

    def __init__(
        self,
        allowed: bool,
        sanitized_text: str,
        redactions: list[dict[str, Any]],
    ):
        self.allowed = allowed
        self.sanitized_text = sanitized_text
        self.redactions = redactions


class OutputValidator:
    """
    Runs deterministic output safety checks.
    """

    @staticmethod
    def validate(text: str) -> OutputValidationResult:

        sanitized_text = text
        redactions = []

        # --------------------------------------------------
        # PII filtering
        # --------------------------------------------------

        sanitized_text, pii_redactions = PIIFilter.redact(sanitized_text)

        redactions.extend(pii_redactions)

        # --------------------------------------------------
        # Sensitive data filtering
        # --------------------------------------------------

        sanitized_text, sensitive_redactions = SensitiveDataFilter.redact(
            sanitized_text
        )

        redactions.extend(sensitive_redactions)

        return OutputValidationResult(
            allowed=True,
            sanitized_text=sanitized_text,
            redactions=redactions,
        )
