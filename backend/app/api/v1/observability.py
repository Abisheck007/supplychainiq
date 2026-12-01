"""Read-only, deployment-operator observability API. Denied by default."""

from __future__ import annotations

from typing import Annotated, AsyncIterator

import httpx

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from app.observability.access import (
    require_deployment_operator,
)

from app.observability.config import (
    ObservabilitySettings,
    get_settings,
)

from app.observability.http_client import (
    TraceNotFound,
    UpstreamError,
)

from app.observability.observability_service import (
    ObservabilityService,
)

from app.observability.schemas import (
    Breakdown,
    Group,
    Health,
    Overview,
    Period,
    TraceDetail,
    TraceList,
    Trends,
)

# ============================================================
# OBSERVABILITY AUTHORIZATION
# ============================================================


async def require_observability_admin(
    _operator: Annotated[
        None,
        Depends(require_deployment_operator),
    ],
) -> None:
    """
    Require an authenticated, explicitly assigned
    deployment-wide observability operator.

    Direct dependency injection ensures that HTTPBearer
    authentication is included in the OpenAPI schema.

    The deployment operator dependency must succeed
    before this function is entered.
    """

    return None


# ============================================================
# DEPLOYMENT SCOPE VALIDATION
# ============================================================


def require_deployment_scope(
    settings: Annotated[
        ObservabilitySettings,
        Depends(get_settings),
    ],
) -> None:

    if settings.scope != "deployment":

        raise HTTPException(
            status_code=503,
            detail="Deployment observability is disabled",
        )


# ============================================================
# RESPONSE SECURITY
# ============================================================


def prevent_caching(
    response: Response,
) -> None:

    response.headers["Cache-Control"] = "no-store"


# ============================================================
# ROUTER INITIALIZATION
# ============================================================

router = APIRouter(
    prefix="/observability",
    tags=["Observability"],
    dependencies=[
        Depends(require_deployment_scope),
        Depends(require_observability_admin),
        Depends(prevent_caching),
    ],
)


# ============================================================
# OBSERVABILITY SERVICE DEPENDENCY
# ============================================================


async def get_service(
    settings: Annotated[
        ObservabilitySettings,
        Depends(get_settings),
    ],
) -> AsyncIterator[ObservabilityService]:

    # Reuse connections across queries within the request.
    # Close the client even when a request is cancelled.
    # Can later move to application lifespan for
    # cross-request connection pooling.

    async with httpx.AsyncClient(
        timeout=settings.timeout_seconds,
        follow_redirects=False,
        trust_env=False,
        limits=httpx.Limits(
            max_connections=4,
            max_keepalive_connections=4,
        ),
    ) as client:

        yield ObservabilityService(
            client,
            settings,
        )


Service = Annotated[
    ObservabilityService,
    Depends(get_service),
]


# ============================================================
# OBSERVABILITY OVERVIEW
# ============================================================


@router.get(
    "/overview",
    response_model=Overview,
)
async def overview(
    service: Service,
    period: Period = "24h",
) -> Overview:

    return await service.overview(period)


# ============================================================
# OBSERVABILITY TRENDS
# ============================================================


@router.get(
    "/trends",
    response_model=Trends,
)
async def trends(
    service: Service,
    period: Period = "24h",
) -> Trends:

    return await service.trends(period)


# ============================================================
# GROUPED METRICS
# ============================================================


@router.get(
    "/metrics/{group}",
    response_model=Breakdown,
)
async def breakdown(
    group: Group,
    service: Service,
    period: Period = "24h",
) -> Breakdown:

    return await service.breakdown(
        group,
        period,
    )


# ============================================================
# DISTRIBUTED TRACE SEARCH
# ============================================================


@router.get(
    "/traces",
    response_model=TraceList,
)
async def traces(
    service: Service,
    period: Period = "1h",
    limit: Annotated[
        int,
        Query(ge=1, le=100),
    ] = 25,
    operation: Annotated[
        str | None,
        Query(min_length=1, max_length=200),
    ] = None,
) -> TraceList:

    try:

        return await service.traces(
            period,
            limit,
            operation,
        )

    except UpstreamError as exc:

        raise HTTPException(
            status_code=503,
            detail="Trace query unavailable",
        ) from exc


# ============================================================
# DISTRIBUTED TRACE DETAILS
# ============================================================


@router.get(
    "/traces/{trace_id}",
    response_model=TraceDetail,
)
async def trace_detail(
    trace_id: str,
    service: Service,
) -> TraceDetail:

    try:

        return await service.jaeger.detail(
            trace_id,
        )

    except TraceNotFound as exc:

        raise HTTPException(
            status_code=404,
            detail="Trace not found",
        ) from exc

    except UpstreamError as exc:

        raise HTTPException(
            status_code=503,
            detail="Trace query unavailable",
        ) from exc


# ============================================================
# OBSERVABILITY INFRASTRUCTURE HEALTH
# ============================================================


@router.get(
    "/health",
    response_model=Health,
)
async def health(
    service: Service,
) -> Health:

    return await service.health()
