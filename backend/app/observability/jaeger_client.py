"""Jaeger Query API v3 adapter (Jaeger 2.22). Stable public trace schemas.

Responses may contain multiple JSON result envelopes and multiple traces.
Only structural fields are returned; raw attributes, events and logs are omitted.
Deployment-wide scope is NOT a tenant isolation mechanism.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

import httpx

from .config import ObservabilitySettings
from .http_client import TraceNotFound, UpstreamError, get_body
from .schemas import SpanView, TraceDetail

TRACE_ID = re.compile(r"(?:[0-9a-f]{16}|[0-9a-f]{32})\Z")
SPAN_ID = re.compile(r"[0-9a-f]{16}\Z")
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _id(value: str, pattern: re.Pattern, width: int) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value) or not int(value, 16):
        raise ValueError("Invalid identifier")
    return value.zfill(width)


def _array(value: object) -> list:
    if not isinstance(value, list):
        raise ValueError("Expected array")
    return value


def _utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def normalize_traces(body: bytes) -> list[TraceDetail]:
    """Decode bounded JSON/JSON streams; group and deduplicate spans by ID."""
    groups: dict[str, dict[str, tuple[SpanView, int, int]]] = {}
    try:
        text = body.decode("utf-8")
        decoder = json.JSONDecoder()
        pos = 0
        while pos < len(text):
            while pos < len(text) and text[pos].isspace():
                pos += 1
            if pos == len(text):
                break
            envelope, pos = decoder.raw_decode(text, pos)
            if not isinstance(envelope, dict) or "error" in envelope:
                raise ValueError("Jaeger stream error")
            result = envelope["result"]
            for resource in _array(result.get("resourceSpans", [])):
                attrs = _array(resource.get("resource", {}).get("attributes", []))
                service = next(
                    (
                        a["value"]["stringValue"]
                        for a in attrs
                        if a["key"] == "service.name"
                    ),
                    "unknown",
                )
                for scope in _array(resource.get("scopeSpans", [])):
                    for span in _array(scope.get("spans", [])):
                        tid = _id(span["traceId"], TRACE_ID, 32)
                        sid = _id(span["spanId"], SPAN_ID, 16)
                        parent = span.get("parentSpanId") or None
                        if parent == "0" * 16:
                            parent = None
                        if parent is not None:
                            parent = _id(parent, SPAN_ID, 16)
                        start = int(span["startTimeUnixNano"])
                        end = int(span["endTimeUnixNano"])
                        if start < 0 or end < start:
                            raise ValueError("Invalid span timestamps")
                        code = span.get("status", {}).get("code", 0)
                        if code in (2, "2", "STATUS_CODE_ERROR"):
                            status = "error"
                        elif code in (1, "1", "STATUS_CODE_OK"):
                            status = "ok"
                        else:
                            status = "unset"
                        # Do not surface span attributes or exception details.
                        view = SpanView(
                            span_id=sid,
                            parent_span_id=parent,
                            operation=span["name"],
                            service=service,
                            start_time=EPOCH + timedelta(microseconds=start // 1000),
                            duration_ms=(end - start) / 1_000_000,
                            status=status,
                        )
                        row = (view, start, end)
                        bucket = groups.setdefault(tid, {})
                        if sid in bucket and bucket[sid] != row:
                            raise ValueError("Conflicting duplicate span")
                        bucket[sid] = row
        traces = []
        for tid, bucket in groups.items():
            rows = sorted(bucket.values(), key=lambda r: (r[1], -r[2], r[0].span_id))
            views = [r[0] for r in rows]
            root = next((s for s in views if s.parent_span_id not in bucket), views[0])
            earliest = rows[0][1]
            traces.append(
                TraceDetail(
                    trace_id=tid,
                    operation=root.operation,
                    service=root.service,
                    start_time=views[0].start_time,
                    duration_ms=(max(r[2] for r in rows) - earliest) / 1_000_000,
                    span_count=len(views),
                    has_error=any(s.status == "error" for s in views),
                    spans=views,
                )
            )
        return sorted(traces, key=lambda t: (t.start_time, t.trace_id), reverse=True)
    except (
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        OverflowError,
        OSError,
    ) as exc:
        raise UpstreamError("Malformed Jaeger v3 response") from exc


class JaegerClient:
    def __init__(self, client: httpx.AsyncClient, settings: ObservabilitySettings):
        self.client = client
        self.settings = settings

    async def _get(
        self, path: str, params: dict | None = None, *, detail: bool = False
    ) -> list[TraceDetail]:
        body = await get_body(
            self.client,
            self.settings.jaeger_url + path,
            timeout=self.settings.timeout_seconds,
            params=params,
            token=self.settings.jaeger_token,
            not_found=detail,
        )
        return normalize_traces(body)

    def _in_scope(self, trace: TraceDetail) -> bool:
        return any(s.service == self.settings.service_name for s in trace.spans)

    async def search(
        self, start: datetime, end: datetime, limit: int, operation: str | None
    ) -> tuple[list[TraceDetail], bool]:
        params = {
            "query.serviceName": self.settings.service_name,
            "query.startTimeMin": _utc(start),
            "query.startTimeMax": _utc(end),
            "query.searchDepth": limit,
        }
        if operation:
            params["query.operationName"] = operation
        traces = await self._get("/api/v3/traces", params)
        scoped = [t for t in traces if self._in_scope(t)]
        return scoped[:limit], len(traces) >= limit

    async def detail(self, trace_id: str) -> TraceDetail:
        try:
            canonical = _id(trace_id, TRACE_ID, 32)
        except ValueError as exc:
            raise TraceNotFound() from exc
        rows = await self._get(f"/api/v3/traces/{canonical}", detail=True)
        for trace in rows:
            if trace.trace_id == canonical and self._in_scope(trace):
                return trace
        raise TraceNotFound()
