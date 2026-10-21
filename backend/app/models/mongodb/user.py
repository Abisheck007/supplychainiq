from datetime import datetime, timezone
from typing import Any

from app.core.security.roles import UserRole


def build_user_document(
    *,
    email: str,
    password_hash: str,
    full_name: str,
    tenant_id: str,
    role: UserRole,
) -> dict[str, Any]:

    now = datetime.now(timezone.utc)

    return {
        "email": email.lower().strip(),
        "password_hash": password_hash,
        "full_name": full_name.strip(),
        "tenant_id": tenant_id,
        "role": role.value,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
