from typing import Any, Dict

from fastapi import APIRouter, Depends

from app.dependencies import get_current_user
from app.schemas.copilot import (
    CopilotCapabilitiesResponse,
    CopilotChatRequest,
    CopilotChatResponse,
)
from app.services.copilot_service import copilot_service

router = APIRouter(
    prefix="/copilot",
    tags=["AI Copilot"],
)


# ============================================================
# GET COPILOT CAPABILITIES
# ============================================================


@router.get(
    "/capabilities",
    response_model=CopilotCapabilitiesResponse,
)
async def get_copilot_capabilities(
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Return the agents currently integrated with Copilot.
    """

    return {
        "success": True,
        "agents": copilot_service.get_capabilities(),
    }


# ============================================================
# COPILOT CHAT
# ============================================================


@router.post(
    "/chat",
    response_model=CopilotChatResponse,
)
async def chat_with_copilot(
    request: CopilotChatRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Accept a natural-language message and route it
    to the appropriate SupplyChainIQ agent.
    """

    return await copilot_service.process_message(
        message=request.message,
        user=current_user,
    )
