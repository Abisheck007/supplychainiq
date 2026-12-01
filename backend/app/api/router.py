from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.guardrails import router as guardrails_router
from app.api.v1.health import router as health_router
from app.api.v1.settings import router as settings_router
from app.api.v1.users import router as users_router
from app.api.v1 import tools
from app.api.v1 import agents
from app.api.v1 import knowledge
from app.api.v1 import evaluations
from app.api.v1 import costs
from app.api.v1.cost_analytics import analytics_router
from app.api.v1 import governance
from app.api.v1.suppliers import router as suppliers_router
from app.api.v1.inventory import router as inventory_router
from app.api.v1.procurement import router as procurement_router
from app.api.v1 import dashboard
from app.api.v1.approvals import router as approvals_router
from app.api.v1.risk import router as risk_router
from app.api.v1.scenarios import router as scenarios_router
from app.api.v1.recommendations import router as recommendations_router
from app.api.v1.copilot import router as copilot_router
from app.api.v1.workflows import router as workflows_router
from app.api.v1.observability import router as observability_router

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
# Settings
# ---------------------------------------------------------

api_router.include_router(
    settings_router,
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

api_router.include_router(
    knowledge.router,
)


# ---------------------------------------------------------
# Evaluations
# ---------------------------------------------------------

api_router.include_router(
    evaluations.router,
)


# ---------------------------------------------------------
# Cost Analysis — Phase 3
# ---------------------------------------------------------

# Register analytics endpoints FIRST.
# This prevents /costs/{record_id} from matching
# /costs/summary, /costs/history, etc.

api_router.include_router(
    analytics_router,
    prefix="/costs",
)


# Existing Phase 1 and Phase 2 cost endpoints.

api_router.include_router(
    costs.router,
)


# ---------------------------------------------------------
# Governance And Security
# ---------------------------------------------------------

api_router.include_router(
    governance.router,
)


# ---------------------------------------------------------
# Supplier
# ---------------------------------------------------------

api_router.include_router(
    suppliers_router,
)


# ---------------------------------------------------------
# Inventory
# ---------------------------------------------------------

api_router.include_router(
    inventory_router,
)


# ---------------------------------------------------------
# Procurement
# ---------------------------------------------------------

api_router.include_router(
    procurement_router,
)


# ---------------------------------------------------------
# Dashboard
# ---------------------------------------------------------

api_router.include_router(
    dashboard.router,
)


# ---------------------------------------------------------
# Approvals
# ---------------------------------------------------------

api_router.include_router(
    approvals_router,
)


# ---------------------------------------------------------
# Risk Analysis
# ---------------------------------------------------------

api_router.include_router(
    risk_router,
)


# ---------------------------------------------------------
# Risk Scenarios
# ---------------------------------------------------------

api_router.include_router(
    scenarios_router,
)


# ---------------------------------------------------------
# Risk Recommendations
# ---------------------------------------------------------

api_router.include_router(
    recommendations_router,
)


# ---------------------------------------------------------
# Copilot
# ---------------------------------------------------------

api_router.include_router(
    copilot_router,
)


# ---------------------------------------------------------
# Workflows
# ---------------------------------------------------------

api_router.include_router(
    workflows_router,
)

# ---------------------------------------------------------
# Observability
# ---------------------------------------------------------
api_router.include_router(
    observability_router,
)
