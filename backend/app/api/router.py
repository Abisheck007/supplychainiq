from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.guardrails import router as guardrails_router
from app.api.v1.health import router as health_router
from app.api.v1.users import router as users_router
from app.api.v1 import tools
from app.api.v1 import agents
from app.api.v1 import knowledge
from app.api.v1 import evaluations
from app.api.v1 import costs
from app.api.v1 import governance

api_router = APIRouter()


# ---------------------------------------------------------
# Health
# ---------------------------------------------------------

api_router.include_router(
    health_router,
)


# ---------------------------------------------------------
# Authentication
# ---------------------------------------------------------

api_router.include_router(
    auth_router,
)


# ---------------------------------------------------------
# Users
# ---------------------------------------------------------

api_router.include_router(
    users_router,
)


# ---------------------------------------------------------
# Guardrails
# ---------------------------------------------------------

api_router.include_router(
    guardrails_router,
)


# ---------------------------------------------------------
# Tools
# ---------------------------------------------------------

api_router.include_router(
    tools.router,
)


# ---------------------------------------------------------
# Agents
# ---------------------------------------------------------

api_router.include_router(
    agents.router,
)

# ---------------------------------------------------------
# Knowledge
# ---------------------------------------------------------
api_router.include_router(knowledge.router)

# ---------------------------------------------------------
# Evaluations
# ---------------------------------------------------------
api_router.include_router(
    evaluations.router,
)


# ---------------------------------------------------------
# Cost Analysis
# ---------------------------------------------------------

api_router.include_router(
    costs.router,
)


# ---------------------------------------------------------
# Governance And Security
# ---------------------------------------------------------
api_router.include_router(governance.router)
