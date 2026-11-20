from app.guardrails.output.output_validator import (
    OutputValidator,
)

from app.schemas.guardrails import GuardrailResult

from app.observability.tracing import (
    span,
    get_current_trace_id,
)

from app.observability.metrics import (
    record_guardrail_execution,
    record_guardrail_block,
)


async def run_output_guardrail(
    text: str,
    sources: list[str] | None = None,
):
    """
    Run all deterministic output guardrail checks.

    Current checks:

        1. PII detection/redaction
        2. Sensitive data detection/redaction

    Future checks:

        3. Hallucination detection
        4. Grounding verification
        5. Policy violation detection
        6. Unsafe content detection

    OpenTelemetry is the source of truth for tracing.
    """

    with span(
        "supplychain.guardrail.output",
        {
            "guardrail.type": "output",
            "guardrail.source_count": len(sources or []),
        },
    ) as guardrail_span:

        trace_id = get_current_trace_id()

        if trace_id:
            guardrail_span.set_attribute(
                "supplychain.trace_id",
                trace_id,
            )

        # --------------------------------------------------
        # IMPORTANT:
        #
        # Do NOT record:
        #
        #   text
        #   sources
        #   sanitized_text
        #   actual redacted values
        #
        # in OpenTelemetry.
        # --------------------------------------------------

        validation = OutputValidator.validate(text)

        results = []

        # ==================================================
        # PII / SENSITIVE DATA RESULT
        # ==================================================

        if validation.redactions:

            results.append(
                GuardrailResult(
                    allowed=True,
                    action="redact",
                    guardrail_type="output",
                    check="sensitive_data",
                    reason=(
                        f"{len(validation.redactions)} " "sensitive value(s) redacted"
                    ),
                    sanitized_value=validation.sanitized_text,
                    metadata={
                        "redactions": validation.redactions,
                        "source_count": len(sources or []),
                    },
                )
            )

            guardrail_span.set_attribute(
                "guardrail.action",
                "redact",
            )

            guardrail_span.set_attribute(
                "guardrail.redaction_count",
                len(validation.redactions),
            )

            record_guardrail_block(
                guardrail_type="output",
                check="sensitive_data",
            )

        else:

            results.append(
                GuardrailResult(
                    allowed=True,
                    action="allow",
                    guardrail_type="output",
                    check="sensitive_data",
                    reason=None,
                    sanitized_value=None,
                    metadata={
                        "redactions": [],
                        "source_count": len(sources or []),
                    },
                )
            )

            guardrail_span.set_attribute(
                "guardrail.action",
                "allow",
            )

            guardrail_span.set_attribute(
                "guardrail.redaction_count",
                0,
            )

        # --------------------------------------------------
        # Telemetry
        # --------------------------------------------------

        guardrail_span.set_attribute(
            "guardrail.result_count",
            len(results),
        )

        record_guardrail_execution(
            guardrail_type="output",
        )

        return (
            validation.sanitized_text,
            results,
        )
