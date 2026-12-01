from typing import Any, Dict, List

from app.knowledge.memory.long_term_memory import (
    long_term_memory,
)

from app.knowledge.memory.episodic_memory import (
    episodic_memory,
)


class MemoryManager:
    """
    Coordinates long-term and episodic memory.
    """

    async def save_long_term(
        self,
        user_id: str,
        memory: Dict[str, Any],
        *,
        tenant_id: str,
    ) -> str:

        return await long_term_memory.save(
            user_id=user_id,
            tenant_id=tenant_id,
            memory=memory,
        )

    async def get_long_term(
        self,
        user_id: str,
        *,
        tenant_id: str,
    ) -> List[Dict[str, Any]]:

        return await long_term_memory.get(
            user_id=user_id,
            tenant_id=tenant_id,
        )

    async def save_episode(
        self,
        user_id: str,
        trace_id: str,
        task: str,
        result: Dict[str, Any],
        *,
        tenant_id: str,
    ) -> str:

        return await episodic_memory.save(
            user_id=user_id,
            tenant_id=tenant_id,
            trace_id=trace_id,
            task=task,
            result=result,
        )

    async def get_recent_episodes(
        self,
        user_id: str,
        *,
        tenant_id: str,
    ) -> List[Dict[str, Any]]:

        return await episodic_memory.get_recent(
            user_id=user_id,
            tenant_id=tenant_id,
        )


memory_manager = MemoryManager()
