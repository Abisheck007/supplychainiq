from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.asynchronous.database import AsyncDatabase

from app.config import settings
from app.dependencies import get_database
from app.schemas.common import HealthResponse

router = APIRouter(
    prefix="/health",
    tags=["Health"],
)


@router.get(
    "",
    response_model=HealthResponse,
)
async def health_check(
    database: AsyncDatabase = Depends(get_database),
) -> HealthResponse:

    await database.command("ping")

    return HealthResponse(
        status="healthy",
        service=settings.app_name,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/live")
async def liveness_check() -> dict:

    return {
        "status": "alive",
        "service": settings.app_name,
        "environment": settings.app_env,
        "timestamp": datetime.now(timezone.utc),
    }


@router.get("/ready")
async def readiness_check(
    database: AsyncDatabase = Depends(get_database),
) -> dict:

    try:
        await database.command("ping")

    except Exception as exc:

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "not_ready",
                "service": settings.app_name,
                "environment": settings.app_env,
                "dependencies": {
                    "mongodb": "unhealthy",
                },
                "error": str(exc),
            },
        ) from exc

    return {
        "status": "ready",
        "service": settings.app_name,
        "environment": settings.app_env,
        "dependencies": {
            "mongodb": "healthy",
        },
        "timestamp": datetime.now(timezone.utc),
    }
