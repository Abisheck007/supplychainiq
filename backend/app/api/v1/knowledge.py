from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from app.dependencies import get_current_user
from app.schemas.knowledge import KnowledgeSearchRequest, MemoryRequest, EpisodeRequest
from app.knowledge.retrieval.retriever import knowledge_retriever
from app.knowledge.memory.memory_manager import memory_manager
from app.knowledge.ownership import require_identifier, require_top_k

router = APIRouter(prefix="/knowledge", tags=["Knowledge"])


def _identity(user: Dict[str, Any]) -> tuple[str, str]:
    try:
        return require_identifier(user.get("user_id"), "user_id"), require_identifier(
            user.get("tenant_id"), "tenant_id"
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=403, detail="Authenticated knowledge ownership required"
        ) from exc


@router.post("/search")
async def search_knowledge(
    payload: KnowledgeSearchRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    _, tenant_id = _identity(current_user)
    try:
        top_k = require_top_k(payload.top_k)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid top_k") from exc
    try:
        results = knowledge_retriever.search(
            query=payload.query, top_k=top_k, tenant_id=tenant_id
        )
        return {"success": True, "query": payload.query, "results": results}
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Knowledge search failed") from exc


@router.post("/memory")
async def save_memory(
    payload: MemoryRequest, current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id, tenant_id = _identity(current_user)
    try:
        memory_id = await memory_manager.save_long_term(
            user_id=user_id, tenant_id=tenant_id, memory=payload.memory
        )
        return {"success": True, "memory_id": memory_id}
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Memory save failed") from exc


@router.get("/memory")
async def get_memory(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id, tenant_id = _identity(current_user)
    try:
        memories = await memory_manager.get_long_term(
            user_id=user_id, tenant_id=tenant_id
        )
        return {"success": True, "memories": memories}
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Memory retrieval failed") from exc


@router.post("/memory/episode")
async def save_episode(
    payload: EpisodeRequest, current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id, tenant_id = _identity(current_user)
    try:
        episode_id = await memory_manager.save_episode(
            user_id=user_id,
            tenant_id=tenant_id,
            trace_id=payload.trace_id or "",
            task=payload.task,
            result=payload.result,
        )
        return {"success": True, "episode_id": episode_id}
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Episode save failed") from exc


@router.get("/memory/episodes")
async def get_recent_episodes(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id, tenant_id = _identity(current_user)
    try:
        episodes = await memory_manager.get_recent_episodes(
            user_id=user_id, tenant_id=tenant_id
        )
        return {"success": True, "episodes": episodes}
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Episode retrieval failed") from exc
