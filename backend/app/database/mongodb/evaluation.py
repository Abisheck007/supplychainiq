from datetime import datetime, timezone
from typing import Any, Dict, Optional


def build_evaluation_document(
    *,
    evaluation_type: str,
    user_id: str,
    tenant_id: Optional[str],
    input_data: Dict[str, Any],
    result: Dict[str, Any],
    trace_id: Optional[str] = None,
) -> Dict[str, Any]:

    return {
        "evaluation_type": evaluation_type,
        "user_id": user_id,
        "tenant_id": tenant_id,
        "trace_id": trace_id,
        "input": input_data,
        "result": result,
        "created_at": datetime.now(timezone.utc),
    }
