from app.database.mongodb.collections import Collections


async def create_indexes() -> None:
    """
    Create required MongoDB indexes.
    """

    # -------------------------
    # USERS
    # -------------------------

    await Collections.users().create_index(
        [
            ("tenant_id", 1),
            ("email", 1),
        ],
        unique=True,
        name="unique_tenant_email",
    )

    await Collections.users().create_index(
        [
            ("tenant_id", 1),
            ("created_at", -1),
        ],
        name="tenant_created_at",
    )

    # -------------------------
    # AGENT RUNS
    # -------------------------

    await Collections.agent_runs().create_index([("trace_id", 1)])

    await Collections.agent_runs().create_index([("created_at", -1)])

    # -------------------------
    # LLM REQUESTS
    # -------------------------

    await Collections.llm_requests().create_index([("trace_id", 1)])

    await Collections.llm_requests().create_index([("created_at", -1)])

    # -------------------------
    # EVALUATIONS
    # -------------------------

    await Collections.evaluations().create_index([("trace_id", 1)])

    await Collections.evaluations().create_index([("created_at", -1)])

    # -------------------------
    # COST RECORDS
    # -------------------------

    await Collections.cost_records().create_index([("trace_id", 1)])

    await Collections.cost_records().create_index([("created_at", -1)])

    # -------------------------
    # GUARDRAIL EVENTS
    # -------------------------

    await Collections.guardrail_events().create_index([("trace_id", 1)])

    await Collections.guardrail_events().create_index([("created_at", -1)])

    # -------------------------
    # AUDIT LOGS
    # -------------------------

    await Collections.audit_logs().create_index(
        [
            ("tenant_id", 1),
            ("created_at", -1),
        ],
        name="tenant_audit_time",
    )

    await Collections.audit_logs().create_index(
        [
            ("user_id", 1),
            ("created_at", -1),
        ],
        name="user_audit_time",
    )

    # -------------------------
    # IDEMPOTENCY
    # -------------------------

    await Collections.idempotency().create_index(
        [
            ("tenant_id", 1),
            ("idempotency_key", 1),
        ],
        unique=True,
        name="unique_tenant_idempotency_key",
    )

    await Collections.idempotency().create_index(
        [
            ("created_at", -1),
        ],
        name="idempotency_created_at",
    )

    # -------------------------
    # PURCHASE ORDERS
    # -------------------------

    await Collections.purchase_orders().create_index(
        [
            ("tenant_id", 1),
            ("idempotency_key", 1),
        ],
        unique=True,
        partialFilterExpression={"idempotency_key": {"$type": "string"}},
        name="uq_purchase_order_tenant_idempotency_key",
    )

    print("[MongoDB] Indexes created successfully")
