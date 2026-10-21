from typing import Any, Dict, Optional

from pydantic import BaseModel, Field

# ==========================================================
# KNOWLEDGE SEARCH
# ==========================================================


class KnowledgeSearchRequest(BaseModel):
    """
    Request model for searching SupplyChainIQ knowledge.
    """

    query: str = Field(
        ...,
        min_length=1,
        description="Knowledge search query",
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of relevant results to return",
    )


class KnowledgeSearchResponse(BaseModel):
    """
    Response model for knowledge search.
    """

    success: bool

    query: str

    results: list[Dict[str, Any]]


# ==========================================================
# LONG-TERM MEMORY
# ==========================================================


class MemoryRequest(BaseModel):
    """
    Request model for storing long-term memory.
    """

    memory: Dict[str, Any]


# ==========================================================
# EPISODIC MEMORY
# ==========================================================


class EpisodeRequest(BaseModel):
    """
    Request model for storing an agent execution episode.
    """

    task: str

    result: Dict[str, Any]

    trace_id: Optional[str] = None
