from typing import Any

from app.core.tracing.trace_context import get_trace_id
from app.database.mongodb.collections import Collections
from app.models.mongodb.guardrail_event import (
    build_guardrail_event,
)
from app.schemas.guardrails import GuardrailResult


class GuardrailService:

    @staticmethod
    async def record_result(
        *,
        result: GuardrailResult,
        user_id: str | None,
        tenant_id: str | None,
        metadata: dict[str, Any] | None = None,
    ) -> None:

        event = build_guardrail_event(
            guardrail_type=result.guardrail_type.value,
            check=result.check,
            action=result.action.value,
            allowed=result.allowed,
            reason=result.reason,
            trace_id=get_trace_id(),
            user_id=user_id,
            tenant_id=tenant_id,
            metadata={
                **result.metadata,
                **(metadata or {}),
            },
        )

        await Collections.guardrail_events().insert_one(event)
