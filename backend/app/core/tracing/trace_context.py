from contextvars import ContextVar


trace_id_context: ContextVar[str | None] = ContextVar(
    "trace_id",
    default=None,
)


def set_trace_id(trace_id: str) -> None:
    """
    Store trace ID for the current execution context.
    """

    trace_id_context.set(trace_id)


def get_trace_id() -> str | None:
    """
    Retrieve the current trace ID.
    """

    return trace_id_context.get()


def clear_trace_id() -> None:
    """
    Clear the current trace ID.
    """

    trace_id_context.set(None)