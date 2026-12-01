"""OpenTelemetry span helpers; public signatures retained."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator, Optional

from opentelemetry import trace
from opentelemetry.trace import Span

TRACER_NAME = "supplychainiq"
tracer = trace.get_tracer(TRACER_NAME)


@contextmanager
def span(name: str, attributes: Optional[dict[str, Any]] = None) -> Iterator[Span]:
    # Avoid leaking database, supplier or customer data in exception events.
    # Preserve error status without exception message or stack trace.
    with tracer.start_as_current_span(
        name,
        record_exception=False,
        set_status_on_exception=False,
    ) as current_span:
        if attributes:
            add_span_attributes(current_span, attributes)
        try:
            yield current_span
        except BaseException:
            current_span.set_status(trace.Status(trace.StatusCode.ERROR))
            raise


def add_span_attributes(span_obj: Span, attributes: dict[str, Any]) -> None:
    if not span_obj.is_recording():
        return
    for key, value in attributes.items():
        if not isinstance(key, str) or not key or value is None:
            continue
        if type(value) in (str, bool, int, float):
            span_obj.set_attribute(key, value)
        elif isinstance(value, (list, tuple)) and (
            not value
            or (
                type(value[0]) in (str, bool, int, float)
                and all(type(v) is type(value[0]) for v in value)
            )
        ):
            span_obj.set_attribute(key, tuple(value))
        # Do not stringify arbitrary objects/dicts into telemetry.


def get_current_trace_id() -> Optional[str]:
    context = trace.get_current_span().get_span_context()
    return format(context.trace_id, "032x") if context.is_valid else None


def get_current_span_id() -> Optional[str]:
    context = trace.get_current_span().get_span_context()
    return format(context.span_id, "016x") if context.is_valid else None
