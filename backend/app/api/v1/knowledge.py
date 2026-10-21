from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_current_user

from app.schemas.knowledge import (
    KnowledgeSearchRequest,
    MemoryRequest,
    EpisodeRequest,
)

from app.knowledge.retrieval.retriever import (
    knowledge_retriever,
)

from app.knowledge.memory.memory_manager import (
    memory_manager,
)

router = APIRouter(
    prefix="/knowledge",
    tags=["Knowledge"],
)


# ==========================================================
# KNOWLEDGE SEARCH
# ==========================================================


@router.post("/search")
async def search_knowledge(
    payload: KnowledgeSearchRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    try:

        results = knowledge_retriever.search(
            query=payload.query,
            top_k=payload.top_k,
        )

        return {
            "success": True,
            "query": payload.query,
            "results": results,
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Knowledge search failed: {str(exc)}",
        )


# ==========================================================
# SAVE LONG-TERM MEMORY
# ==========================================================


@router.post("/memory")
async def save_memory(
    payload: MemoryRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    user_id = str(
        current_user.get(
            "user_id",
            current_user.get(
                "id",
                "unknown",
            ),
        )
    )

    try:

        memory_id = await memory_manager.save_long_term(
            user_id=user_id,
            memory=payload.memory,
        )

        return {
            "success": True,
            "memory_id": memory_id,
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Memory save failed: {str(exc)}",
        )


# ==========================================================
# GET LONG-TERM MEMORY
# ==========================================================


@router.get("/memory")
async def get_memory(
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    user_id = str(
        current_user.get(
            "user_id",
            current_user.get(
                "id",
                "unknown",
            ),
        )
    )

    try:

        memories = await memory_manager.get_long_term(
            user_id=user_id,
        )

        return {
            "success": True,
            "memories": memories,
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Memory retrieval failed: {str(exc)}",
        )


# ==========================================================
# SAVE EPISODE
# ==========================================================


@router.post("/memory/episode")
async def save_episode(
    payload: EpisodeRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    user_id = str(
        current_user.get(
            "user_id",
            current_user.get(
                "id",
                "unknown",
            ),
        )
    )

    try:

        episode_id = await memory_manager.save_episode(
            user_id=user_id,
            trace_id=payload.trace_id or "",
            task=payload.task,
            result=payload.result,
        )

        return {
            "success": True,
            "episode_id": episode_id,
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Episode save failed: {str(exc)}",
        )


# ==========================================================
# GET RECENT EPISODES
# ==========================================================


@router.get("/memory/episodes")
async def get_recent_episodes(
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    user_id = str(
        current_user.get(
            "user_id",
            current_user.get(
                "id",
                "unknown",
            ),
        )
    )

    try:

        episodes = await memory_manager.get_recent_episodes(
            user_id=user_id,
        )

        return {
            "success": True,
            "episodes": episodes,
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=("Episode retrieval failed: " f"{str(exc)}"),
        )
