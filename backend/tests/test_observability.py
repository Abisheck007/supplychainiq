from __future__ import annotations

import asyncio
import json
import pytest
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.observability import router, require_observability_admin, get_service
from app.observability.config import ObservabilitySettings, get_settings
from app.observability.http_client import TraceNotFound, UpstreamError
from app.observability.jaeger_client import JaegerClient, normalize_traces
from app.observability.observability_service import ObservabilityService
from app.observability.prometheus_client import PrometheusClient
from app.observability.queries import Queries

TRACE_ID = "a" * 32


def envelope(trace_id=TRACE_ID, service="supplychainiq-backend", *, child=True):
    spans = [
        {
            "traceId": trace_id,
            "spanId": "a" * 16,
            "name": "workflow",
            "startTimeUnixNano": "1700000000000000000",
            "endTimeUnixNano": "1700000001000000000",
            "attributes": [
                {"key": "secret", "value": {"stringValue": "do-not-return"}}
            ],
        }
    ]
    if child:
        spans.append(
            {
                "traceId": trace_id,
                "spanId": "b" * 16,
                "parentSpanId": "a" * 16,
                "name": "tool",
                "startTimeUnixNano": "1700000000100000000",
                "endTimeUnixNano": "1700000000600000000",
                "status": {"code": 2},
            }
        )
    return {
        "result": {
            "resourceSpans": [
                {
                    "resource": {
                        "attributes": [
                            {"key": "service.name", "value": {"stringValue": service}}
                        ]
                    },
                    "scopeSpans": [{"spans": spans}],
                }
            ]
        }
    }


RAW_TRACE = envelope()


def vector(value):
    return {
        "status": "success",
        "data": {
            "resultType": "vector",
            "result": (
                []
                if value is None
                else [{"metric": {}, "value": [1700000000, str(value)]}]
            ),
        },
    }


def test_queries_are_fixed_and_counter_reset_aware():
    q = Queries(ObservabilitySettings(prometheus_service_label="exported_job"))
    expression = q.overview(900)["workflow_successes"]
    assert 'job="otel-collector"' in expression
    assert 'exported_job="supplychainiq-backend"' in expression
    assert 'workflow_status="success"' in expression
    assert "sum(increase(" in expression and "[900s]" in expression
    assert "histogram_quantile(0.95" in q.overview(900)["workflow_p95_duration_ms"]


def test_scalar_zero_missing_nan_and_failure():
    async def run():
        def handler(request):
            query = request.url.params["query"]
            if query == "failure":
                return httpx.Response(503)
            return httpx.Response(
                200, json=vector({"zero": 0, "none": None, "nan": "NaN"}[query])
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            prom = PrometheusClient(client, ObservabilitySettings())
            end = datetime.now(timezone.utc)
            assert (await prom.scalar("zero", end)).value == 0
            assert (await prom.scalar("none", end)).status == "no_data"
            assert (await prom.scalar("nan", end)).value is None
            try:
                await prom.scalar("failure", end)
            except UpstreamError:
                pass
            else:
                raise AssertionError("Expected upstream failure")

    asyncio.run(run())


def test_overview_partial_failure_and_ratio():
    async def run():
        def handler(request):
            query = request.url.params["query"]
            if "llm_calls" in query:
                return httpx.Response(503)
            value = 8 if 'workflow_status="success"' in query else 10
            return httpx.Response(200, json=vector(value))

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            data = await ObservabilityService(client, ObservabilitySettings()).overview(
                "1h"
            )
            assert data.status == "partial"
            assert data.metrics["llm_calls"].status == "unavailable"
            assert data.metrics["workflow_success_rate_pct"].value == 80

    asyncio.run(run())


def test_trace_normalization_and_redaction():
    trace = normalize_traces(json.dumps(RAW_TRACE).encode())[0]
    assert trace.duration_ms == 1000
    assert trace.has_error
    assert trace.spans[1].parent_span_id == trace.spans[0].span_id
    assert trace.spans[0].status == "unset"
    assert "do-not-return" not in trace.model_dump_json()


def test_trace_scope_and_missing():
    async def run():
        def handler(request):
            return httpx.Response(200, json=RAW_TRACE)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            jaeger = JaegerClient(
                client, ObservabilitySettings(service_name="different-service")
            )
            try:
                await jaeger.detail(TRACE_ID)
            except TraceNotFound:
                pass
            else:
                raise AssertionError("Trace outside scope was returned")

    asyncio.run(run())


def make_app():
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    return app


def test_api_denied_by_default_and_unconfigured_auth():
    app = make_app()
    app.dependency_overrides[get_settings] = lambda: ObservabilitySettings()
    with TestClient(app) as client:
        assert client.get("/api/v1/observability/overview").status_code == 503
    app.dependency_overrides[get_settings] = lambda: ObservabilitySettings(
        scope="deployment"
    )
    with TestClient(app) as client:
        assert client.get("/api/v1/observability/overview").status_code == 503


def test_api_contract_and_validation():
    app = make_app()
    settings = ObservabilitySettings(scope="deployment")
    app.dependency_overrides[get_settings] = lambda: settings
    # Mock-only authorization. Never use in the actual application.
    app.dependency_overrides[require_observability_admin] = lambda: None

    async def service():
        def handler(request):
            if request.url.path.startswith("/api/v3/traces/"):
                return httpx.Response(200, json=RAW_TRACE)
            return httpx.Response(200, json=vector(None))

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            yield ObservabilityService(client, settings)

    app.dependency_overrides[get_service] = service
    with TestClient(app) as client:
        base = "/api/v1/observability"
        response = client.get(base + "/overview?period=1h")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.json()["status"] == "no_data"
        assert client.get(base + "/overview?period=invalid").status_code == 422
        assert client.get(base + "/traces?limit=101").status_code == 422
        assert client.get(base + "/traces/invalid").status_code == 404
        assert client.get(base + f"/traces/{TRACE_ID}").json()["has_error"] is True


def test_health_independent_components():
    async def run():
        def handler(request):
            return httpx.Response(503 if request.url.port == 16686 else 200)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            health = await ObservabilityService(
                client, ObservabilitySettings()
            ).health()
            assert health.status == "degraded"
            assert health.components["jaeger"].status == "unavailable"

    asyncio.run(run())


def test_v3_search_groups_multiple_traces_and_envelopes():
    async def run():
        def handler(request):
            assert request.url.path == "/api/v3/traces"
            assert request.url.params["query.serviceName"] == "supplychainiq-backend"
            assert request.url.params["query.operationName"] == "workflow"
            assert request.url.params["query.searchDepth"] == "2"
            assert request.url.params["query.startTimeMin"].endswith("Z")
            first = envelope(child=False)
            second = envelope()
            second["result"]["resourceSpans"][0]["scopeSpans"][0]["spans"] = second[
                "result"
            ]["resourceSpans"][0]["scopeSpans"][0]["spans"][1:]
            third = envelope("c" * 32)
            return httpx.Response(
                200, content="\n".join(map(json.dumps, [first, second, third]))
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            now = datetime.now(timezone.utc)
            traces, reached = await JaegerClient(
                client, ObservabilitySettings()
            ).search(now, now, 2, "workflow")
            assert len(traces) == 2 and reached
            assert all(t.span_count == 2 for t in traces)

    asyncio.run(run())


def test_v3_stream_failure_is_not_empty_data():
    with pytest.raises(UpstreamError):
        normalize_traces(json.dumps(RAW_TRACE).encode() + b'\n{"error":{"code":13}}')
    with pytest.raises(UpstreamError):
        normalize_traces(b'{"result":')
    assert normalize_traces(b'{"result":{}}') == []


def test_v3_health_path():
    async def run():
        def handler(request):
            if request.url.port == 16686:
                assert request.url.path == "/api/v3/services"
            return httpx.Response(200)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            assert (
                await ObservabilityService(client, ObservabilitySettings()).health()
            ).status == "reachable"

    asyncio.run(run())
