"""Process-level OpenTelemetry lifecycle. Initialize before serving requests."""
from __future__ import annotations

import logging
import os
from threading import RLock
from uuid import uuid4

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.pymongo import PymongoInstrumentor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.view import View, ExplicitBucketHistogramAggregation
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

logger = logging.getLogger(__name__)
# Keep original public constants for compatibility.
SERVICE_NAME = os.getenv("OTEL_SERVICE_NAME", "supplychainiq-backend")
SERVICE_VERSION = os.getenv("OTEL_SERVICE_VERSION", "0.1.0")
OTEL_EXPORTER_OTLP_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")

_tracer_provider: TracerProvider | None = None
_meter_provider: MeterProvider | None = None
_lock = RLock()
_state = "new"
_app = None


def _insecure(endpoint: str) -> bool:
    value = os.getenv("OTEL_EXPORTER_OTLP_INSECURE")
    if value is None:
        return endpoint.startswith("http://")
    if value.lower() not in {"true", "false", "1", "0"}:
        raise ValueError("OTEL_EXPORTER_OTLP_INSECURE must be true or false")
    return value.lower() in {"true", "1"}


def workflow_duration_view() -> View:
    return View(instrument_name="supplychainiq.workflow.duration.v2", aggregation=ExplicitBucketHistogramAggregation(
        boundaries=[0, 100, 250, 500, 1000, 2500, 5000, 10000, 15000, 30000,
                    60000, 120000, 300000, 600000, 1800000, 3600000,
                    7200000, 21600000, 43200000, 86400000, 172800000,
                    604800000],
    ))


def initialize_telemetry(app) -> None:
    global _tracer_provider, _meter_provider, _state, _app
    with _lock:
        if _state == "running" and _app is app:
            return
        if _state != "new":
            raise RuntimeError("OpenTelemetry providers are process-global; initialize once per worker process")
        endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", OTEL_EXPORTER_OTLP_ENDPOINT)
        insecure = _insecure(endpoint)
        interval = int(os.getenv("OTEL_METRIC_EXPORT_INTERVAL", "15000"))
        if interval < 1000:
            raise ValueError("OTEL_METRIC_EXPORT_INTERVAL must be at least 1000 ms")
        resource = Resource.create({
            "service.name": os.getenv("OTEL_SERVICE_NAME", SERVICE_NAME),
            "service.version": os.getenv("OTEL_SERVICE_VERSION", SERVICE_VERSION),
            "service.instance.id": os.getenv("OTEL_SERVICE_INSTANCE_ID") or str(uuid4()),
            "deployment.environment": os.getenv("ENVIRONMENT", "development"),
        })
        _state = "initializing"
        try:
            _tracer_provider = TracerProvider(resource=resource)
            _tracer_provider.add_span_processor(BatchSpanProcessor(
                OTLPSpanExporter(endpoint=endpoint, insecure=insecure)
            ))
            reader = PeriodicExportingMetricReader(
                OTLPMetricExporter(endpoint=endpoint, insecure=insecure),
                export_interval_millis=interval,
            )
            _meter_provider = MeterProvider(
                resource=resource, metric_readers=[reader], views=[
                    workflow_duration_view(),
                ],
            )
            trace.set_tracer_provider(_tracer_provider)
            metrics.set_meter_provider(_meter_provider)
            if (trace.get_tracer_provider() is not _tracer_provider
                    or metrics.get_meter_provider() is not _meter_provider):
                raise RuntimeError("An OpenTelemetry provider was already installed; use one initialization path")
            FastAPIInstrumentor.instrument_app(app)
            HTTPXClientInstrumentor().instrument()
            try:
                PymongoInstrumentor().instrument()
            except Exception:
                logger.warning("MongoDB instrumentation could not be initialized", exc_info=True)
            _app = app
            _state = "running"
        except Exception:
            shutdown_telemetry()
            raise


def shutdown_telemetry() -> None:
    global _tracer_provider, _meter_provider, _state, _app
    with _lock:
        if _state in {"new", "stopped"}:
            return
        try:
            for provider in (_tracer_provider, _meter_provider):
                if provider is not None:
                    try:
                        provider.shutdown()
                    except Exception:
                        logger.exception("OpenTelemetry provider shutdown failed")
        finally:
            _tracer_provider = _meter_provider = None
            _app = None
            # The OTel global provider cannot be reset using its public API.
            _state = "stopped"
