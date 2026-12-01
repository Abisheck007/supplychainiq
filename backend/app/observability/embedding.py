"""Telemetry for actual local embedding inference, not LLM or billing events."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from time import perf_counter

from opentelemetry import metrics
from app.observability.execution import execution_span

logger = logging.getLogger(__name__)
meter = metrics.get_meter("supplychainiq")
embedding_calls = meter.create_counter(
    "supplychainiq.embedding.calls",
    unit="1",
    description="Actual embedding encode attempts by outcome.",
)
embedding_inputs = meter.create_counter(
    "supplychainiq.embedding.inputs",
    unit="1",
    description="Input texts in successful embedding encode operations.",
)
embedding_duration = meter.create_histogram(
    "supplychainiq.embedding.duration",
    unit="ms",
    description="Elapsed duration of embedding encode attempts.",
)


def _model_label(model_name: str) -> str:
    # Bound labels to the currently verified model. Future configured models
    # can be added deliberately; no query text, paths or user IDs are labels.
    if model_name in {"all-MiniLM-L6-v2", "sentence-transformers/all-MiniLM-L6-v2"}:
        return "all-MiniLM-L6-v2"
    return "other"


def _record(instrument, method: str, value, attributes: dict) -> None:
    try:
        getattr(instrument, method)(value, attributes)
    except Exception:
        logger.warning("Embedding telemetry recording failed")


@contextmanager
def observe_embedding(model_name: str, operation: str, input_count: int):
    """One attempt per actual encode call; never log input or output content."""
    attrs = {
        "embedding.model": _model_label(model_name),
        "embedding.operation": (
            operation if operation in {"query", "documents"} else "other"
        ),
    }
    with execution_span("supplychain.embedding.encode", attrs) as current:
        current.set_attribute("embedding.input_count", input_count)
        start = perf_counter()
        outcome = "error"
        try:
            yield
            outcome = "success"
        finally:
            duration = (perf_counter() - start) * 1000
            current.set_attribute("embedding.outcome", outcome)
            labels = {**attrs, "embedding.outcome": outcome}
            _record(embedding_calls, "add", 1, labels)
            _record(embedding_duration, "record", duration, labels)
            if outcome == "success":
                _record(embedding_inputs, "add", input_count, attrs)
