"""Provider-independent frontend aggregation and partial-failure handling."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import httpx

from .config import ObservabilitySettings
from .http_client import UpstreamError, reachable
from .jaeger_client import JaegerClient
from .prometheus_client import PrometheusClient
from .queries import PERIOD_SECONDS, TREND_STEP, Queries
from .schemas import (
    Breakdown,
    ComponentHealth,
    DataStatus,
    Group,
    Health,
    MetricValue,
    Overview,
    Period,
    TraceList,
    TraceSummary,
    Trends,
    Window,
)


def window_for(period: Period) -> Window:
    end = datetime.now(timezone.utc).replace(microsecond=0)
    return Window(
        start=end - timedelta(seconds=PERIOD_SECONDS[period]), end=end, period=period
    )


def aggregate_status(states: list[DataStatus]) -> DataStatus:
    if not states or all(s == "no_data" for s in states):
        return "no_data"
    if all(s == "unavailable" for s in states):
        return "unavailable"
    if all(s == "available" for s in states):
        return "available"
    return "partial"


class ObservabilityService:
    def __init__(self, client: httpx.AsyncClient, settings: ObservabilitySettings):
        self.client = client
        self.settings = settings
        self.prometheus = PrometheusClient(client, settings)
        self.jaeger = JaegerClient(client, settings)
        self.queries = Queries(settings)
        self._limit = asyncio.Semaphore(4)

    async def _run(self, catalog: dict[str, str], call, fallback):
        async def one(key, query):
            async with self._limit:
                try:
                    return key, await call(query)
                except UpstreamError:
                    return key, fallback()

        return dict(await asyncio.gather(*(one(k, q) for k, q in catalog.items())))

    async def overview(self, period: Period) -> Overview:
        window = window_for(period)
        metrics = await self._run(
            self.queries.overview(PERIOD_SECONDS[period]),
            lambda q: self.prometheus.scalar(q, window.end),
            lambda: MetricValue(status="unavailable"),
        )
        total, success = metrics["workflow_executions"], metrics["workflow_successes"]
        ratio = None
        if total.value is not None and total.value > 0 and success.value is not None:
            candidate = 100 * success.value / total.value
            if 0 <= candidate <= 100:
                ratio = candidate
        ratio_status = aggregate_status([total.status, success.status])
        if ratio is None and ratio_status == "available":
            ratio_status = "no_data"
        metrics["workflow_success_rate_pct"] = MetricValue(
            value=ratio, status=ratio_status
        )
        return Overview(
            window=window,
            status=aggregate_status([m.status for m in metrics.values()]),
            metrics=metrics,
        )

    async def breakdown(self, group: Group, period: Period) -> Breakdown:
        window = window_for(period)
        result = await self._run(
            self.queries.breakdown(group, PERIOD_SECONDS[period]),
            lambda q: self.prometheus.breakdown(q, window.end),
            lambda: ([], "unavailable"),
        )
        statuses = {k: v[1] for k, v in result.items()}
        return Breakdown(
            window=window,
            status=aggregate_status(list(statuses.values())),
            series={k: v[0] for k, v in result.items()},
            series_status=statuses,
        )

    async def trends(self, period: Period) -> Trends:
        window = window_for(period)
        step = TREND_STEP[period]
        result = await self._run(
            self.queries.trends(step),
            lambda q: self.prometheus.trend(q, window.start, window.end, step),
            lambda: ([], "unavailable"),
        )
        statuses = {k: v[1] for k, v in result.items()}
        return Trends(
            window=window,
            step_seconds=step,
            status=aggregate_status(list(statuses.values())),
            series={k: v[0] for k, v in result.items()},
            series_status=statuses,
        )

    async def traces(
        self, period: Period, limit: int, operation: str | None
    ) -> TraceList:
        window = window_for(period)
        traces, reached = await self.jaeger.search(
            window.start, window.end, limit, operation
        )
        summaries = [TraceSummary(**t.model_dump(exclude={"spans"})) for t in traces]
        return TraceList(
            window=window, traces=summaries, limit=limit, limit_reached=reached
        )

    async def health(self) -> Health:
        s = self.settings
        targets = {
            "prometheus": (s.prometheus_url + "/-/ready", s.prometheus_token),
            "jaeger": (s.jaeger_url + "/api/v3/services", s.jaeger_token),
            "collector": (s.collector_url + "/", None),
        }
        results = await asyncio.gather(
            *(
                reachable(self.client, url, timeout=s.timeout_seconds, token=token)
                for url, token in targets.values()
            )
        )
        return Health(
            checked_at=datetime.now(timezone.utc),
            status=(
                "reachable"
                if all(results)
                else "degraded" if any(results) else "unavailable"
            ),
            components={
                key: ComponentHealth(status="reachable" if ok else "unavailable")
                for key, ok in zip(targets, results)
            },
        )
