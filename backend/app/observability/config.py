"""Server-only settings. No request may choose an upstream URL or PromQL."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit


def _url(name: str, default: str) -> str:
    value = os.getenv(name, default).rstrip("/")
    parsed = urlsplit(value)
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname
            or parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise ValueError(f"Invalid {name}")
    return value


@dataclass(frozen=True)
class ObservabilitySettings:
    scope: str = "disabled"
    prometheus_url: str = "http://localhost:9090"
    jaeger_url: str = "http://localhost:16686"
    collector_url: str = "http://localhost:13133"
    service_name: str = "supplychainiq-backend"
    prometheus_job: str = "otel-collector"
    # Prometheus normally renames conflicting exporter job labels to exported_job.
    # Empty means a dedicated collector/job; set to exported_job after verification
    # if multiple services share the collector.
    prometheus_service_label: str = ""
    timeout_seconds: float = 5.0
    prometheus_token: str | None = None
    jaeger_token: str | None = None


@lru_cache(maxsize=1)
def get_settings() -> ObservabilitySettings:
    timeout = float(os.getenv("OBSERVABILITY_TIMEOUT_SECONDS", "5"))
    if not 1 <= timeout <= 15:
        raise ValueError("OBSERVABILITY_TIMEOUT_SECONDS must be between 1 and 15")
    service_label = os.getenv("OBSERVABILITY_PROMETHEUS_SERVICE_LABEL", "")
    if service_label not in {"", "exported_job", "service_name"}:
        raise ValueError("Unsupported OBSERVABILITY_PROMETHEUS_SERVICE_LABEL")
    return ObservabilitySettings(
        scope=os.getenv("OBSERVABILITY_SCOPE", "disabled"),
        prometheus_url=_url("OBSERVABILITY_PROMETHEUS_URL", "http://localhost:9090"),
        jaeger_url=_url("OBSERVABILITY_JAEGER_URL", "http://localhost:16686"),
        collector_url=_url("OBSERVABILITY_COLLECTOR_URL", "http://localhost:13133"),
        service_name=os.getenv("OTEL_SERVICE_NAME", "supplychainiq-backend"),
        prometheus_job=os.getenv("OBSERVABILITY_PROMETHEUS_JOB", "otel-collector"),
        prometheus_service_label=service_label,
        timeout_seconds=timeout,
        prometheus_token=os.getenv("OBSERVABILITY_PROMETHEUS_TOKEN") or None,
        jaeger_token=os.getenv("OBSERVABILITY_JAEGER_TOKEN") or None,
    )
