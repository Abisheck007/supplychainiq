"""Fail closed if MongoDB cannot enforce tenant-scoped mutation deduplication."""


async def require_tenant_idempotency_index(collection) -> None:
    indexes = await collection.index_information()
    for definition in indexes.values():
        keys = definition.get("key", [])
        if (
            definition.get("unique") is True
            and len(keys) == 2
            and {key for key, _ in keys} == {"tenant_id", "idempotency_key"}
            and not definition.get("sparse")
            and not definition.get("partialFilterExpression")
            and all(direction in (1, -1) for _, direction in keys)
        ):
            return
    raise RuntimeError(
        "Required unique tenant/idempotency index is missing; mutation refused."
    )
