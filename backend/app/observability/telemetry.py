from __future__ import annotations

import os
from typing import Optional

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import (
    OTLPMetricExporter,
)
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
    OTLPSpanExporter,
)
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.pymongo import PymongoInstrumentor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

SERVICE_NAME = os.getenv(
    "OTEL_SERVICE_NAME",
    "supplychainiq-backend",
)

SERVICE_VERSION = os.getenv(
    "OTEL_SERVICE_VERSION",
    "0.1.0",
)

OTEL_EXPORTER_OTLP_ENDPOINT = os.getenv(
    "OTEL_EXPORTER_OTLP_ENDPOINT",
    "http://localhost:4317",
)


_tracer_provider: Optional[TracerProvider] = None
_meter_provider: Optional[MeterProvider] = None


def initialize_telemetry(app) -> None:
    """
    Initialize OpenTelemetry tracing and metrics.

    This function should be called once during application startup
    before the application begins serving requests.
    """

    global _tracer_provider
    global _meter_provider

    resource = Resource.create(
        {
            "service.name": SERVICE_NAME,
            "service.version": SERVICE_VERSION,
            "deployment.environment": os.getenv(
                "ENVIRONMENT",
                "development",
            ),
        }
    )

    # ============================================================
    # TRACING
    # ============================================================

    _tracer_provider = TracerProvider(
        resource=resource,
    )

    span_exporter = OTLPSpanExporter(
        endpoint=OTEL_EXPORTER_OTLP_ENDPOINT,
        insecure=True,
    )

    span_processor = BatchSpanProcessor(
        span_exporter,
    )

    _tracer_provider.add_span_processor(
        span_processor,
    )

    trace.set_tracer_provider(
        _tracer_provider,
    )

    # ============================================================
    # METRICS
    # ============================================================

    metric_exporter = OTLPMetricExporter(
        endpoint=OTEL_EXPORTER_OTLP_ENDPOINT,
        insecure=True,
    )

    metric_reader = PeriodicExportingMetricReader(
        metric_exporter,
        export_interval_millis=15000,
    )

    _meter_provider = MeterProvider(
        resource=resource,
        metric_readers=[
            metric_reader,
        ],
    )

    metrics.set_meter_provider(
        _meter_provider,
    )

    # ============================================================
    # AUTOMATIC INSTRUMENTATION
    # ============================================================

    FastAPIInstrumentor.instrument_app(
        app,
    )

    HTTPXClientInstrumentor().instrument()

    try:
        PymongoInstrumentor().instrument()
    except Exception:
        # Do not prevent the application from starting if
        # MongoDB instrumentation is unavailable.
        pass


def shutdown_telemetry() -> None:
    """
    Flush and shut down OpenTelemetry providers.
    """

    global _tracer_provider
    global _meter_provider

    if _tracer_provider is not None:
        _tracer_provider.shutdown()
        _tracer_provider = None

    if _meter_provider is not None:
        _meter_provider.shutdown()
        _meter_provider = None
