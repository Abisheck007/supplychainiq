"""
Timeout utilities for SupplyChainIQ.
"""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import Callable
from functools import wraps
from typing import Any


class OperationTimeoutError(TimeoutError):
    """
    Raised when a reliability-controlled operation
    exceeds its configured timeout.
    """

    def __init__(
        self,
        operation: str,
        timeout_seconds: float,
    ):
        self.operation = operation
        self.timeout_seconds = timeout_seconds

        super().__init__(
            f"Operation '{operation}' exceeded "
            f"timeout of {timeout_seconds} seconds."
        )


async def run_with_timeout(
    function: Callable[..., Any],
    *args: Any,
    timeout_seconds: float,
    operation: str | None = None,
    **kwargs: Any,
) -> Any:
    """
    Execute an operation with an enforced timeout.
    """

    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be greater than zero.")

    operation_name = operation or function.__name__

    try:

        result = function(*args, **kwargs)

        if inspect.isawaitable(result):
            return await asyncio.wait_for(
                result,
                timeout=timeout_seconds,
            )

        return result

    except asyncio.TimeoutError as exc:

        raise OperationTimeoutError(
            operation=operation_name,
            timeout_seconds=timeout_seconds,
        ) from exc


def timeout(
    timeout_seconds: float,
    *,
    operation: str | None = None,
):
    """
    Decorator for async operations.

    Example:

        @timeout(10)
        async def call_supplier_api():
            ...
    """

    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be greater than zero.")

    def decorator(function: Callable[..., Any]):

        @wraps(function)
        async def wrapper(*args: Any, **kwargs: Any):

            return await run_with_timeout(
                function,
                *args,
                timeout_seconds=timeout_seconds,
                operation=operation or function.__name__,
                **kwargs,
            )

        return wrapper

    return decorator
