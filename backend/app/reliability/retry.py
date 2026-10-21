"""
Retry utilities for SupplyChainIQ.

Provides:
- Async retry execution
- Exponential backoff
- Configurable retryable exceptions
- Maximum delay protection
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import random
from collections.abc import Callable
from functools import wraps
from typing import Any

from app.reliability.exceptions import RetryExhaustedError

logger = logging.getLogger(__name__)


DEFAULT_RETRY_EXCEPTIONS = (
    TimeoutError,
    ConnectionError,
)


def calculate_backoff(
    attempt: int,
    *,
    base_delay: float = 0.5,
    max_delay: float = 10.0,
    jitter: bool = True,
) -> float:
    """
    Calculate exponential backoff delay.

    Example:

        attempt 1 -> ~0.5 sec
        attempt 2 -> ~1 sec
        attempt 3 -> ~2 sec
        attempt 4 -> ~4 sec
    """

    delay = min(
        base_delay * (2 ** max(attempt - 1, 0)),
        max_delay,
    )

    if jitter:
        delay = random.uniform(
            delay * 0.5,
            delay,
        )

    return delay


async def retry_async(
    function: Callable[..., Any],
    *args: Any,
    max_attempts: int = 3,
    base_delay: float = 0.5,
    max_delay: float = 10.0,
    retry_exceptions: tuple[type[Exception], ...] = DEFAULT_RETRY_EXCEPTIONS,
    **kwargs: Any,
) -> Any:
    """
    Execute an async function with retry support.

    The function is retried only for configured
    retryable exceptions.
    """

    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1.")

    last_exception: Exception | None = None

    for attempt in range(1, max_attempts + 1):

        try:
            result = function(*args, **kwargs)

            if inspect.isawaitable(result):
                result = await result

            return result

        except retry_exceptions as exc:

            last_exception = exc

            if attempt >= max_attempts:
                break

            delay = calculate_backoff(
                attempt,
                base_delay=base_delay,
                max_delay=max_delay,
            )

            logger.warning(
                "Retrying operation after failure: "
                "attempt=%s/%s delay=%.2fs error=%s",
                attempt,
                max_attempts,
                delay,
                str(exc),
            )

            await asyncio.sleep(delay)

    raise RetryExhaustedError(
        "Operation failed after all retry attempts.",
        attempts=max_attempts,
        last_exception=last_exception,
    )


def retry(
    *,
    max_attempts: int = 3,
    base_delay: float = 0.5,
    max_delay: float = 10.0,
    retry_exceptions: tuple[type[Exception], ...] = DEFAULT_RETRY_EXCEPTIONS,
):
    """
    Decorator for retrying async functions.

    Example:

        @retry(max_attempts=3)
        async def call_external_service():
            ...
    """

    def decorator(function: Callable[..., Any]):

        @wraps(function)
        async def wrapper(*args: Any, **kwargs: Any):

            return await retry_async(
                function,
                *args,
                max_attempts=max_attempts,
                base_delay=base_delay,
                max_delay=max_delay,
                retry_exceptions=retry_exceptions,
                **kwargs,
            )

        return wrapper

    return decorator
