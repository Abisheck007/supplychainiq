"""Adapter for Prometheus stable HTTP query API."""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite

import httpx

from .config import ObservabilitySettings
from .http_client import UpstreamError, get_json
from .schemas import DataStatus, MetricRow, MetricValue, Point


def finite(value) -> float | None:
    try:
        number = float(value)
        return number if isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


class PrometheusClient:
    def __init__(self, client: httpx.AsyncClient, settings: ObservabilitySettings):
        self.client = client
        self.settings = settings

    async def _query(self, path: str, params: dict, expected: str) -> tuple[list, bool]:
        data = await get_json(self.client, self.settings.prometheus_url + path,
                              timeout=self.settings.timeout_seconds, params=params,
                              token=self.settings.prometheus_token)
        payload = data.get("data")
        if (data.get("status") != "success" or not isinstance(payload, dict)
                or payload.get("resultType") != expected
                or not isinstance(payload.get("result"), list)):
            raise UpstreamError("Unexpected Prometheus result")
        if not all(isinstance(row, dict) for row in payload["result"]):
            raise UpstreamError("Unexpected Prometheus series")
        return payload["result"], bool(data.get("warnings") or data.get("infos"))

    async def scalar(self, query: str, end: datetime) -> MetricValue:
        rows, warned = await self._query("/api/v1/query", {"query": query, "time": end.timestamp()}, "vector")
        if len(rows) > 1:
            raise UpstreamError("Expected a single aggregate")
        sample = rows[0].get("value") if rows else None
        value = finite(sample[1]) if isinstance(sample, list) and len(sample) == 2 else None
        return MetricValue(value=value, status="partial" if warned else ("available" if value is not None else "no_data"))

    async def breakdown(self, query: str, end: datetime) -> tuple[list[MetricRow], DataStatus]:
        rows, warned = await self._query("/api/v1/query", {"query": query, "time": end.timestamp()}, "vector")
        output = []
        for row in rows:
            sample = row.get("value")
            labels = row.get("metric")
            if not isinstance(labels, dict) or not isinstance(sample, list) or len(sample) != 2:
                raise UpstreamError("Malformed Prometheus sample")
            value = finite(sample[1])
            if value is not None:
                output.append(MetricRow(labels={str(k): str(v) for k, v in labels.items()}, value=value))
        output.sort(key=lambda row: row.value, reverse=True)
        status = "partial" if warned or (output and len(output) != len(rows)) else ("available" if output else "no_data")
        return output, status

    async def trend(self, query: str, start: datetime, end: datetime, step: int) -> tuple[list[Point], DataStatus]:
        rows, warned = await self._query("/api/v1/query_range", {
            "query": query, "start": start.timestamp() + step, "end": end.timestamp(), "step": step,
        }, "matrix")
        if len(rows) > 1:
            raise UpstreamError("Expected a single aggregate series")
        samples = rows[0].get("values") if rows else []
        if not isinstance(samples, list):
            raise UpstreamError("Malformed Prometheus range")
        points = []
        for sample in samples:
            if not isinstance(sample, list) or len(sample) != 2 or finite(sample[0]) is None:
                raise UpstreamError("Malformed Prometheus range sample")
            try:
                timestamp = datetime.fromtimestamp(float(sample[0]), timezone.utc)
            except (ValueError, OverflowError, OSError) as exc:
                raise UpstreamError("Invalid Prometheus timestamp") from exc
            points.append(Point(timestamp=timestamp, value=finite(sample[1])))
        valid = sum(point.value is not None for point in points)
        status = "partial" if warned or (valid and valid < len(points)) else ("available" if valid else "no_data")
        return points, status
