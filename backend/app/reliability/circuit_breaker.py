"""
Circuit breaker implementation for SupplyChainIQ.

States:

    CLOSED
       |
       | failures exceed threshold
       v
     OPEN
       |
       | recovery timeout
       v
   HALF_OPEN
       |
       | success
       v
    CLOSED

       HALF_OPEN
          |
          | failure
          v
         OPEN
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from enum import Enum
from typing import Any, Callable

from app.reliability.exceptions import CircuitOpenError

logger = logging.getLogger(__name__)


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """
    Protects external or unstable dependencies from
    repeated cascading failures.
    """

    def __init__(
        self,
        name: str,
        *,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        success_threshold: int = 1,
    ):
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be at least 1.")

        if recovery_timeout <= 0:
            raise ValueError("recovery_timeout must be greater than zero.")

        if success_threshold < 1:
            raise ValueError("success_threshold must be at least 1.")

        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.success_threshold = success_threshold

        self.state = CircuitState.CLOSED

        self.failure_count = 0
        self.success_count = 0

        self.opened_at: float | None = None

        self._lock = asyncio.Lock()

    def _can_attempt(self) -> bool:

        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:

            if self.opened_at is None:
                return False

            elapsed = time.monotonic() - self.opened_at

            if elapsed >= self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                self.success_count = 0

                logger.info(
                    "Circuit '%s' transitioned OPEN -> HALF_OPEN.",
                    self.name,
                )

                return True

            return False

        return True

    async def before_call(self) -> None:

        async with self._lock:

            if not self._can_attempt():

                raise CircuitOpenError(
                    self.name,
                    (f"Circuit '{self.name}' is open. " "Request blocked temporarily."),
                )

    async def record_success(self) -> None:

        async with self._lock:

            if self.state == CircuitState.HALF_OPEN:

                self.success_count += 1

                if self.success_count >= self.success_threshold:

                    self.state = CircuitState.CLOSED
                    self.failure_count = 0
                    self.success_count = 0
                    self.opened_at = None

                    logger.info(
                        "Circuit '%s' transitioned " "HALF_OPEN -> CLOSED.",
                        self.name,
                    )

                return

            self.failure_count = 0

    async def record_failure(self) -> None:

        async with self._lock:

            self.success_count = 0
            self.failure_count += 1

            if self.state == CircuitState.HALF_OPEN:

                self.state = CircuitState.OPEN
                self.opened_at = time.monotonic()

                logger.warning(
                    "Circuit '%s' transitioned " "HALF_OPEN -> OPEN.",
                    self.name,
                )

                return

            if self.failure_count >= self.failure_threshold:

                self.state = CircuitState.OPEN
                self.opened_at = time.monotonic()

                logger.warning(
                    "Circuit '%s' transitioned " "CLOSED -> OPEN after %s failures.",
                    self.name,
                    self.failure_count,
                )

    async def execute(
        self,
        function: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> Any:

        await self.before_call()

        try:

            result = function(*args, **kwargs)

            if inspect.isawaitable(result):
                result = await result

        except Exception:

            await self.record_failure()

            raise

        await self.record_success()

        return result

    def status(self) -> dict[str, Any]:

        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout": self.recovery_timeout,
            "opened_at": self.opened_at,
        }


class CircuitBreakerRegistry:
    """
    Central registry for application circuit breakers.
    """

    def __init__(self):
        self._breakers: dict[str, CircuitBreaker] = {}

    def get_or_create(
        self,
        name: str,
        **kwargs: Any,
    ) -> CircuitBreaker:

        if name not in self._breakers:

            self._breakers[name] = CircuitBreaker(
                name=name,
                **kwargs,
            )

        return self._breakers[name]

    def get(self, name: str) -> CircuitBreaker | None:
        return self._breakers.get(name)

    def list_status(self) -> list[dict[str, Any]]:

        return [breaker.status() for breaker in self._breakers.values()]


circuit_breaker_registry = CircuitBreakerRegistry()
