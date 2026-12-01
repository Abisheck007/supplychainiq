from app.database.mongodb.collections import Collections
from app.reliability.unique_index import require_tenant_idempotency_index

PURCHASE_ORDER_INDEX_NAME = "uq_purchase_orders_tenant_idempotency"


def _valid_purchase_order_key(field: str) -> dict:
    value = "$" + field
    return {
        "$cond": [
            {"$eq": [{"$type": value}, "string"]},
            {"$ne": [{"$trim": {"input": value}}, ""]},
            False,
        ]
    }


async def ensure_purchase_order_index() -> None:
    """Require a full unique index without automatically rewriting legacy data."""
    collection = Collections.purchase_orders()
    try:
        await require_tenant_idempotency_index(collection)
    except RuntimeError:
        # Only scan when a suitable full index is absent.
        valid = {
            "$and": [
                _valid_purchase_order_key("tenant_id"),
                _valid_purchase_order_key("idempotency_key"),
            ]
        }
        invalid = await collection.count_documents({"$expr": {"$not": [valid]}})
        if invalid:
            raise RuntimeError(
                "Purchase orders contain invalid tenant/idempotency keys. "
                "Run the reviewed offline migration before startup."
            )
        # Use the same new name as scripts.repair_purchase_order_index.
        # Do not drop or change the old partial index during startup.
        await collection.create_index(
            [("tenant_id", 1), ("idempotency_key", 1)],
            unique=True,
            name=PURCHASE_ORDER_INDEX_NAME,
        )
        await require_tenant_idempotency_index(collection)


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

    # Phase D: tenant-scoped date filters and stable history ordering.
    await Collections.evaluations().create_index(
        [("tenant_id", 1), ("created_at", -1), ("_id", -1)],
        name="tenant_evaluation_history",
    )
    await Collections.evaluations().create_index(
        [("tenant_id", 1), ("evaluation_type", 1), ("created_at", -1), ("_id", -1)],
        name="tenant_evaluation_type_history",
    )
    await Collections.evaluation_feedback().create_index(
        [("tenant_id", 1), ("evaluation_id", 1)],
        name="tenant_evaluation_feedback",
    )

    # -------------------------
    # COST RECORDS
    # -------------------------

    await Collections.cost_records().create_index([("trace_id", 1)])

    await Collections.cost_records().create_index([("created_at", -1)])

    # All cost dashboard queries must use authenticated tenant scope.
    await Collections.cost_records().create_index(
        [("tenant_id", 1), ("created_at", -1)],
        name="tenant_cost_created_at",
    )

    await Collections.cost_records().create_index(
        [("tenant_id", 1), ("cost_type", 1), ("created_at", -1)],
        name="tenant_cost_type_created_at",
    )

    # Legacy cost documents without an idempotency key are not indexed here.
    await Collections.cost_records().create_index(
        [("tenant_id", 1), ("idempotency_key", 1)],
        unique=True,
        partialFilterExpression={"idempotency_key": {"$type": "string"}},
        name="unique_tenant_cost_idempotency_key",
    )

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

    await ensure_purchase_order_index()

    print("[MongoDB] Indexes created successfully")

    # -------------------------
    # APPROVAL REQUESTS
    # -------------------------

    # Supports status-filtered approval history
    await Collections.approval_requests().create_index(
        [
            ("tenant_id", 1),
            ("status", 1),
            ("created_at", -1),
        ],
        name="tenant_approval_status_created_at",
    )

    # Supports all-status approval history
    await Collections.approval_requests().create_index(
        [
            ("tenant_id", 1),
            ("created_at", -1),
        ],
        name="tenant_approval_created_at",
    )

    print("[MongoDB] Indexes created successfully")
    # -------------------------
    # RISK ASSESSMENTS
    # -------------------------

    await Collections.risk_assessments().create_index(
        [
            ("tenant_id", 1),
            ("created_at", -1),
        ],
        name="tenant_risk_assessments_created_at",
    )

    await Collections.risk_assessments().create_index(
        [
            ("tenant_id", 1),
            ("assessment_id", 1),
        ],
        unique=True,
        name="unique_tenant_risk_assessment_id",
    )

    # -------------------------
    # RISK SCENARIOS
    # -------------------------

    await Collections.risk_scenarios().create_index(
        [
            ("tenant_id", 1),
            ("created_at", -1),
        ],
        name="tenant_risk_scenarios_created_at",
    )

    await Collections.risk_scenarios().create_index(
        [
            ("tenant_id", 1),
            ("scenario_id", 1),
        ],
        unique=True,
        name="unique_tenant_risk_scenario_id",
    )

    print("[MongoDB] All indexes created successfully")

    await Collections.workflows().create_index(
        [
            ("tenant_id", 1),
            ("created_at", -1),
        ],
        name="tenant_workflows_created_at",
    )

    await Collections.workflows().create_index(
        [
            ("workflow_id", 1),
            ("tenant_id", 1),
        ],
        unique=True,
        name="unique_tenant_workflow_id",
    )

    await Collections.workflow_steps().create_index(
        [
            ("workflow_id", 1),
            ("tenant_id", 1),
        ],
        name="tenant_workflow_steps",
    )
