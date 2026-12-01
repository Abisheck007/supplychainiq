"""Bounded HTTP reads and sanitized upstream errors."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx


class UpstreamError(Exception):
    pass


class TraceNotFound(Exception):
    pass


async def get_body(
    client: httpx.AsyncClient,
    url: str,
    *,
    timeout: float,
    params: dict | None = None,
    token: str | None = None,
    not_found: bool = False,
) -> bytes:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        async with asyncio.timeout(timeout):
            async with client.stream(
                "GET", url, params=params, headers=headers
            ) as response:
                if response.status_code == 404 and not_found:
                    raise TraceNotFound()
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > 16 * 1024 * 1024:
                        raise UpstreamError("Upstream response exceeded size limit")
        return bytes(body)
    except (httpx.HTTPError, TimeoutError, ValueError) as exc:
        raise UpstreamError("Telemetry query failed") from exc


async def get_json(
    client: httpx.AsyncClient,
    url: str,
    *,
    timeout: float,
    params: dict | None = None,
    token: str | None = None,
    not_found: bool = False,
) -> dict[str, Any]:
    body = await get_body(
        client, url, timeout=timeout, params=params, token=token, not_found=not_found
    )
    try:
        data = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise UpstreamError("Invalid upstream JSON") from exc
    if not isinstance(data, dict):
        raise UpstreamError("Unexpected upstream payload")
    return data


async def reachable(
    client: httpx.AsyncClient, url: str, *, timeout: float, token: str | None = None
) -> bool:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        async with asyncio.timeout(timeout):
            async with client.stream("GET", url, headers=headers) as response:
                return 200 <= response.status_code < 300
    except (httpx.HTTPError, TimeoutError):
        return False
