import uuid

from app.core.tracing.trace_context import (
    clear_trace_id,
    get_trace_id,
    set_trace_id,
)


def generate_trace_id() -> str:
    """
    Generate a unique trace ID.
    """

    return str(uuid.uuid4())


def start_trace(trace_id: str | None = None) -> str:
    """
    Start a new trace or use an existing trace ID.
    """

    trace_id = trace_id or generate_trace_id()

    set_trace_id(trace_id)

    return trace_id


def current_trace_id() -> str | None:
    """
    Return the current trace ID.
    """

    return get_trace_id()


def end_trace() -> None:
    """
    Clear the current trace context.
    """

    clear_trace_id()
