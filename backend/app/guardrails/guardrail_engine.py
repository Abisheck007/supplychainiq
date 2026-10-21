from app.guardrails.input.input_validator import validate_input
from app.schemas.guardrails import GuardrailResult

from app.observability.tracing import (
    span,
    get_current_trace_id,
)

from app.observability.metrics import (
    record_guardrail_execution,
    record_guardrail_block,
)


class GuardrailEngine:
    """
    Central guardrail execution engine.

    OpenTelemetry is the source of truth for tracing.

    Input guardrail flow:

        User Input
            ↓
        Guardrail Engine
            ↓
        Input Validator
            ↓
        Guardrail Results
            ↓
        ALLOW / BLOCK
    """

    @staticmethod
    async def validate_input(
        text: str,
        *,
        user_id: str | None = None,
        tenant_id: str | None = None,
    ) -> tuple[str, list[GuardrailResult]]:

        # ==================================================
        # INPUT GUARDRAIL SPAN
        # ==================================================

        with span(
            "supplychain.guardrail.input",
            {
                "guardrail.type": "input",
            },
        ) as guardrail_span:

            # --------------------------------------------------
            # Get current OpenTelemetry trace
            # --------------------------------------------------

            trace_id = get_current_trace_id()

            if trace_id:
                guardrail_span.set_attribute(
                    "supplychain.trace_id",
                    trace_id,
                )

            # --------------------------------------------------
            # IMPORTANT:
            #
            # Do NOT put:
            #
            #   text
            #   user_id
            #   tenant_id
            #
            # into telemetry.
            #
            # They may contain sensitive information.
            # --------------------------------------------------

            results = validate_input(text)

            # --------------------------------------------------
            # Determine blocking result
            # --------------------------------------------------

            blocked = next(
                (result for result in results if not result.allowed),
                None,
            )

            # --------------------------------------------------
            # Safe telemetry attributes
            # --------------------------------------------------

            guardrail_span.set_attribute(
                "guardrail.result_count",
                len(results),
            )

            guardrail_span.set_attribute(
                "guardrail.blocked",
                blocked is not None,
            )

            if blocked:
                guardrail_span.set_attribute(
                    "guardrail.action",
                    blocked.action,
                )

                guardrail_span.set_attribute(
                    "guardrail.check",
                    blocked.check,
                )

                record_guardrail_block(
                    guardrail_type="input",
                    check=blocked.check,
                )

            record_guardrail_execution(
                guardrail_type="input",
            )

            # --------------------------------------------------
            # Preserve existing behavior
            # --------------------------------------------------

            return text, results


guardrail_engine = GuardrailEngine()
