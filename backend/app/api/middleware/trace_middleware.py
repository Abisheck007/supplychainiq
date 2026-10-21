import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.tracing.trace_manager import (
    end_trace,
    start_trace,
)

from app.observability.metrics.system_metrics import (
    system_metrics,
)

from app.observability.logging.logger import get_logger

logger = get_logger(__name__)


class TraceMiddleware(BaseHTTPMiddleware):
    """
    Creates and propagates a trace ID for every request.
    """

    async def dispatch(
        self,
        request: Request,
        call_next,
    ):

        incoming_trace_id = request.headers.get("X-Trace-ID")

        trace_id = start_trace(incoming_trace_id)

        request.state.trace_id = trace_id

        start_time = time.perf_counter()

        try:

            response = await call_next(request)

            duration_ms = (time.perf_counter() - start_time) * 1000

            response.headers["X-Trace-ID"] = trace_id

            logger.info(
                "HTTP request completed",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=round(
                    duration_ms,
                    2,
                ),
            )

            return response

        except Exception as exc:

            duration_ms = (time.perf_counter() - start_time) * 1000

            logger.error(
                "HTTP request failed",
                method=request.method,
                path=request.url.path,
                duration_ms=round(
                    duration_ms,
                    2,
                ),
                error=str(exc),
            )

            raise

        finally:
            end_trace()
