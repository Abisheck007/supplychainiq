"""Deployment-wide observability access; independent of tenant administration."""

from __future__ import annotations

import json
import os
from typing import Annotated

from fastapi import Depends, HTTPException

from app.api.middleware.auth_middleware import get_current_user


def _configured_operators() -> set[tuple[str, str]]:
    raw = os.getenv("OBSERVABILITY_DEPLOYMENT_OPERATORS", "")
    try:
        entries = json.loads(raw)
        if not isinstance(entries, list) or not entries:
            raise ValueError("Expected nonempty operator list")

        operators: set[tuple[str, str]] = set()
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) != {"tenant_id", "user_id"}:
                raise ValueError("Invalid operator entry")
            tenant_id = entry["tenant_id"]
            user_id = entry["user_id"]
            for value in (tenant_id, user_id):
                if not isinstance(value, str) or not value.strip() or value != value.strip() or "*" in value:
                    raise ValueError("Invalid operator identifier")
            operators.add((tenant_id, user_id))
        return operators
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Deployment operator access is not configured",
        ) from exc


async def require_deployment_operator(
    current_user: Annotated[dict, Depends(get_current_user)],
) -> None:
    operators = _configured_operators()
    tenant_id = current_user.get("tenant_id")
    user_id = current_user.get("user_id")
    if (
        current_user.get("role") != "admin"
        or not tenant_id
        or not user_id
        or (str(tenant_id), str(user_id)) not in operators
    ):
        raise HTTPException(
            status_code=403,
            detail="Deployment observability permission required",
        )
