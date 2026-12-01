from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.config import settings
from app.lifespan import lifespan

from app.observability.telemetry import (
    initialize_telemetry,
)

# ============================================================
# APPLICATION INITIALIZATION
# ============================================================

app = FastAPI(
    title=settings.app_name,
    description=("Enterprise Agentic AI Platform " "for Supply Chain Intelligence"),
    version="0.1.0",
    debug=settings.debug,
    lifespan=lifespan,
)


# ============================================================
# CORS — ALLOW LOCAL REACT / VITE FRONTEND
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# OPENTELEMETRY INITIALIZATION
# ============================================================

initialize_telemetry(app)


# ============================================================
# API ROUTES
# ============================================================

app.include_router(
    api_router,
    prefix=settings.api_v1_prefix,
)


# ============================================================
# ROOT ENDPOINT
# ============================================================


@app.get("/")
async def root():

    return {
        "service": settings.app_name,
        "status": "running",
        "version": "0.1.0",
    }
