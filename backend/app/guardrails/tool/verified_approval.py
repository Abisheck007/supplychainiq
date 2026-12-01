"""Validate a workflow approval against authoritative persisted state."""

from decimal import Decimal, InvalidOperation
from typing import Any

from app.schemas.procurement_pricing import approved_order_arguments
from app.governance.approval_service import approval_service
from app.governance.authorization import AuthorizationService
from app.workflows.workflow_service import workflow_service


def _proposal_matches(proposal: Any, arguments: dict[str, Any]) -> bool:
    try:
        expected = approved_order_arguments(proposal)
        if type(arguments.get("quantity")) is not int:
            return False
        if type(arguments.get("amount")) not in (int, float):
            return False
        return all(
            expected[field] == arguments.get(field)
            for field in ("product_id", "supplier_id", "quantity")
        ) and Decimal(str(expected["amount"])) == Decimal(str(arguments["amount"]))
    except (InvalidOperation, KeyError, ValueError, TypeError):
        return False


async def matches_verified_approval(
    *,
    approval: Any,
    arguments: dict[str, Any],
    user: dict[str, Any],
    idempotency_key: str | None,
) -> bool:
    # Only the internal workflow resumption path is supported, not client claims.
    if not isinstance(approval, dict) or user.get("role") != "admin":
        return False
    tenant = user.get("tenant_id")
    approval_id = approval.get("_id")
    if not isinstance(approval_id, str) or not tenant or not user.get("user_id"):
        return False
    try:
        persisted = await approval_service.get_approved_request(
            approval_id=approval_id, tenant_id=tenant
        )
    except ValueError:
        return False
    if (
        not persisted
        or persisted.get("_id") != approval_id
        or persisted.get("tenant_id") != tenant
        or persisted.get("status") != "approved"
    ):
        return False
    if (
        persisted.get("action") != "create_purchase_order"
        or persisted.get("resource") != "purchase_order"
    ):
        return False
    # Existing workflow creation explicitly requires an admin approver.
    if (
        persisted.get("required_role") != "admin"
        or not persisted.get("approved_by")
        or not persisted.get("approved_at")
    ):
        return False
    approver = {"role": persisted.get("approved_by_role")}
    if not AuthorizationService.has_role(
        approver, "admin"
    ) or not AuthorizationService.has_permission(approver, "approval.approve"):
        return False
    payload = persisted.get("payload")
    if not isinstance(payload, dict):
        return False
    workflow_id = payload.get("workflow_id")
    if not isinstance(workflow_id, str) or not workflow_id:
        return False
    if idempotency_key != f"workflow:{workflow_id}:create_purchase_order":
        return False
    proposal = payload.get("purchase_order", payload)
    if not _proposal_matches(proposal, arguments):
        return False
    workflow = await workflow_service.get(workflow_id=workflow_id, tenant_id=tenant)
    if (
        not workflow
        or workflow.get("tenant_id") != tenant
        or workflow.get("workflow_id") != workflow_id
        or workflow.get("approval_id") != approval_id
        or workflow.get("workflow_name") != "purchase_replenishment"
    ):
        return False
    if workflow.get("status") not in {"waiting_for_approval", "approved"}:
        return False
    return _proposal_matches(workflow.get("purchase_order"), arguments)
