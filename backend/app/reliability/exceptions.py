"""
Reliability-related exceptions for SupplyChainIQ.
"""


class ReliabilityError(Exception):
    """
    Base exception for reliability failures.
    """

    pass


class RetryExhaustedError(ReliabilityError):
    """
    Raised when all retry attempts have been exhausted.
    """

    def __init__(
        self,
        message: str,
        *,
        attempts: int,
        last_exception: Exception | None = None,
    ):
        super().__init__(message)

        self.attempts = attempts
        self.last_exception = last_exception


class CircuitOpenError(ReliabilityError):
    """
    Raised when a circuit breaker is open and
    execution is temporarily blocked.
    """

    def __init__(
        self,
        circuit_name: str,
        message: str | None = None,
    ):
        self.circuit_name = circuit_name

        super().__init__(message or f"Circuit '{circuit_name}' is open.")
