from typing import Any, Dict

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from app.agents.base.agent_context import AgentContext
from app.agents.base.agent_registry import agent_registry

from app.dependencies import get_current_user
from app.schemas.agents import (
    AgentRunRequest,
    OrchestrationRequest,
)

from app.orchestration.orchestrator import (
    orchestrator,
    OrchestrationError,
)

from app.observability.tracing import get_current_trace_id
from app.observability.execution import run_instrumented_agent

router = APIRouter(
    prefix="/agents",
    tags=["Agents"],
)


# ==========================================================
# RUN REGISTERED AGENT
# ==========================================================


@router.post("/run")
async def run_agent(
    payload: AgentRunRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Execute a registered SupplyChainIQ agent.

    OpenTelemetry is the source of truth for tracing.

    Flow:

        HTTP Request
            ↓
        OpenTelemetry HTTP Span
            ↓
        Agent Endpoint Span
            ↓
        Authentication
            ↓
        Agent Registry
            ↓
        Agent
            ↓
        Tool Executor
            ↓
        Tool Guardrail
            ↓
        Tool
            ↓
        Business Service
            ↓
        MongoDB
            ↓
        Agent Result
    """

    # ======================================================
    # 1. GET AGENT
    # ======================================================

    agent = agent_registry.get(payload.agent_name)

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(f"Agent '{payload.agent_name}' " f"is not registered."),
        )

    # ======================================================
    # 2. GET CURRENT OPENTELEMETRY TRACE
    # ======================================================

    trace_id = get_current_trace_id()

    # ======================================================
    # 3. AGENT EXECUTION SPAN
    # ======================================================

    try:

        context = AgentContext(
            user=current_user,
            trace_id=trace_id,
            metadata=payload.metadata or {},
        )
        result = await run_instrumented_agent(
            agent,
            task=payload.task,
            context=context,
            source="agent_api",
        )
        return result.to_dict()

    # ======================================================
    # PERMISSION ERROR
    # ======================================================

    except PermissionError as exc:

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )

    # ======================================================
    # VALIDATION / BUSINESS ERROR
    # ======================================================

    except ValueError as exc:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    # ======================================================
    # UNEXPECTED ERROR
    # ======================================================

    except Exception as exc:

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Agent execution failed.",
        )


# ==========================================================
# LIST REGISTERED AGENTS
# ==========================================================


@router.get("")
async def list_agents(
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    List registered SupplyChainIQ agents.
    """

    agents = agent_registry.list_agents()

    return {
        "success": True,
        "agents": [
            {
                "name": agent.name,
                "description": agent.description,
            }
            for agent in agents
        ],
    }


# ==========================================================
# ORCHESTRATE REQUEST
# ==========================================================


@router.post("/orchestrate")
async def orchestrate_request(
    request: OrchestrationRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Execute a SupplyChainIQ request through the
    orchestration and planning layer.

    OpenTelemetry tracing is handled by:

        FastAPI
            ↓
        HTTP Span
            ↓
        Orchestrator Span
            ↓
        Planning Span
            ↓
        Routing Span
            ↓
        Agent Execution Span

    Flow:

        HTTP Request
            ↓
        Authentication
            ↓
        Orchestrator
            ↓
        Planner
            ↓
        Agent Router
            ↓
        Agent
            ↓
        Tool Executor
            ↓
        Result
    """

    try:

        result = await orchestrator.execute(
            task=request.task,
            user=current_user,
            metadata=request.metadata,
        )

        return result

    except OrchestrationError as exc:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
