from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator, Optional

from opentelemetry import trace
from opentelemetry.trace import Span

TRACER_NAME = "supplychainiq"


tracer = trace.get_tracer(
    TRACER_NAME,
)


@contextmanager
def span(
    name: str,
    attributes: Optional[dict[str, Any]] = None,
) -> Iterator[Span]:
    """
    Create a SupplyChainIQ OpenTelemetry span.
    """

    with tracer.start_as_current_span(name) as current_span:

        if attributes:
            for key, value in attributes.items():

                if value is None:
                    continue

                current_span.set_attribute(
                    key,
                    str(value),
                )

        try:
            yield current_span

        except Exception as exc:

            current_span.record_exception(
                exc,
            )

            current_span.set_status(
                trace.Status(
                    trace.StatusCode.ERROR,
                    str(exc),
                )
            )

            raise


def add_span_attributes(
    span_obj: Span,
    attributes: dict[str, Any],
) -> None:
    """
    Safely add attributes to an existing span.
    """

    for key, value in attributes.items():

        if value is None:
            continue

        span_obj.set_attribute(
            key,
            str(value),
        )


def get_current_trace_id() -> Optional[str]:
    """
    Return the current OpenTelemetry trace ID.
    """

    current_span = trace.get_current_span()

    if current_span is None:
        return None

    span_context = current_span.get_span_context()

    if not span_context.is_valid:
        return None

    return format(
        span_context.trace_id,
        "032x",
    )


def get_current_span_id() -> Optional[str]:
    """
    Return the current OpenTelemetry span ID.
    """

    current_span = trace.get_current_span()

    if current_span is None:
        return None

    span_context = current_span.get_span_context()

    if not span_context.is_valid:
        return None

    return format(
        span_context.span_id,
        "016x",
    )
