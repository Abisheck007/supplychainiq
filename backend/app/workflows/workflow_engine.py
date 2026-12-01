from datetime import datetime, timezone
from uuid import uuid4
from typing import Any

from app.schemas.procurement_pricing import approved_order_arguments, calculate_total
from app.agents.base.agent_context import AgentContext
from app.agents.base.agent_registry import agent_registry
from app.observability.tracing import get_current_trace_id
from app.observability.execution import run_instrumented_agent, workflow_phase
from opentelemetry import trace

from app.governance.approval_service import approval_service
from app.workflows.workflow_service import workflow_service
from app.workflows.workflow_registry import workflow_registry
from app.workflows.workflow_models import WorkflowStatus, StepStatus
from app.tools.registry.tool_executor import tool_executor


class WorkflowExecutionError(Exception):
    pass


class WorkflowEngine:

    @workflow_phase("start")
    async def execute_purchase_replenishment(
        self,
        *,
        payload: dict[str, Any],
        user: dict[str, Any],
    ) -> dict[str, Any]:

        tenant_id = user.get("tenant_id")
        user_id = user.get("user_id")

        if not tenant_id or not user_id:
            raise ValueError("Authenticated tenant and user are required.")

        workflow_definition = workflow_registry.get("purchase_replenishment")

        if not workflow_definition:
            raise WorkflowExecutionError("Workflow is not registered.")

        workflow_id = str(uuid4())
        trace.get_current_span().set_attribute("workflow.id", workflow_id)
        trace_id = get_current_trace_id()

        required = [
            "product_id",
            "supplier_id",
            "quantity",
            "amount",
        ]

        missing = [key for key in required if payload.get(key) is None]

        if missing:
            raise ValueError(f"Missing workflow fields: {', '.join(missing)}")

        expected_total = calculate_total(payload["quantity"], payload["amount"])

        steps = [
            {
                "step_id": "inventory_check",
                "agent_name": "inventory_agent",
                "status": StepStatus.PENDING.value,
                "input": {"product_id": payload["product_id"]},
                "output": None,
                "error": None,
            },
            {
                "step_id": "supplier_validation",
                "agent_name": "supplier_agent",
                "status": StepStatus.PENDING.value,
                "input": {"supplier_id": payload["supplier_id"]},
                "output": None,
                "error": None,
            },
            {
                "step_id": "procurement_proposal",
                "agent_name": "procurement_agent",
                "status": StepStatus.PENDING.value,
                "input": payload,
                "output": None,
                "error": None,
            },
        ]

        document = {
            "workflow_id": workflow_id,
            "workflow_name": "purchase_replenishment",
            "tenant_id": str(tenant_id),
            "user_id": str(user_id),
            "status": WorkflowStatus.RUNNING.value,
            "trace_id": trace_id,
            "steps": steps,
            "approval_id": None,
            "purchase_order": None,
        }

        await workflow_service.create(document)

        shared_arguments = dict(payload)

        try:
            # Step 1: Inventory check
            inventory_result = await self._run_agent(
                agent_name="inventory_agent",
                task=f"Check inventory for {payload['product_id']}",
                arguments={"product_id": payload["product_id"]},
                user=user,
                workflow_id=workflow_id,
                trace_id=trace_id,
                step_id="inventory_check",
            )

            inventory_data = self._result_data(inventory_result)

            if not inventory_data.get("found"):
                raise WorkflowExecutionError(
                    "The requested product was not found in inventory."
                )

            # Step 2: Supplier validation
            supplier_result = await self._run_agent(
                agent_name="supplier_agent",
                task=f"Validate supplier {payload['supplier_id']}",
                arguments={"supplier_id": payload["supplier_id"]},
                user=user,
                workflow_id=workflow_id,
                trace_id=trace_id,
                step_id="supplier_validation",
            )

            supplier_data = self._result_data(supplier_result)

            if not supplier_data.get("found"):
                raise WorkflowExecutionError("The requested supplier was not found.")

            # Step 3: Prepare procurement proposal
            proposal_result = await self._run_agent(
                agent_name="procurement_agent",
                task="Prepare a purchase order proposal.",
                arguments=shared_arguments,
                user=user,
                workflow_id=workflow_id,
                trace_id=trace_id,
                step_id="procurement_proposal",
            )

            proposal = self._result_data(proposal_result)
            # Never create an approval for a malformed or changed monetary proposal.
            proposed_order = approved_order_arguments(proposal)
            if proposed_order != {
                "supplier_id": str(payload["supplier_id"]).strip().upper(),
                "product_id": str(payload["product_id"]).strip().upper(),
                "quantity": payload["quantity"],
                "amount": expected_total,
            }:
                raise WorkflowExecutionError(
                    "Procurement proposal does not match the workflow input."
                )

            # Human approval is required before creating the PO.
            # Store the exact proposal fields in the approval payload
            # so the executor can verify the approved proposal later.

            approval_payload = {
                **proposal,
                "workflow_id": workflow_id,
            }

            approval_id = await approval_service.create_request(
                user=user,
                action="create_purchase_order",
                resource="purchase_order",
                reason=(f"Purchase order proposal for " f"{payload['product_id']}"),
                payload=approval_payload,
                required_role="admin",
                trace_id=trace_id,
            )

            updated = await workflow_service.update(
                workflow_id,
                str(tenant_id),
                {
                    "status": WorkflowStatus.WAITING_FOR_APPROVAL.value,
                    "approval_id": approval_id,
                    "approval_status": "pending",
                    "purchase_order": proposal,
                    "steps": self._completed_steps(
                        inventory_data,
                        supplier_data,
                        proposal,
                    ),
                },
                expected_status=WorkflowStatus.RUNNING.value,
            )

            if not updated:
                raise WorkflowExecutionError(
                    "Workflow approval state could not be persisted."
                )

            return {
                "success": True,
                "workflow_id": workflow_id,
                "status": WorkflowStatus.WAITING_FOR_APPROVAL.value,
                "approval_id": approval_id,
                "proposal": proposal,
                "message": "Workflow paused. Human approval is required.",
                "trace_id": trace_id,
            }

        except Exception as exc:
            await workflow_service.transition_terminal(
                workflow_id,
                str(tenant_id),
                expected_statuses=(WorkflowStatus.RUNNING.value,),
                updates={
                    "status": WorkflowStatus.FAILED.value,
                    "error": str(exc),
                },
            )
            raise

    @workflow_phase("resume")
    async def resume_approved_purchase_replenishment(
        self,
        *,
        workflow_id: str,
        user: dict[str, Any],
    ) -> dict[str, Any]:

        tenant_id = user.get("tenant_id")

        if not tenant_id or not user.get("user_id"):
            raise ValueError("Authenticated tenant and user are required.")

        if user.get("role") != "admin":
            raise PermissionError("Only an admin can resume this purchase workflow.")

        # 1. Fetch workflow within authenticated tenant.
        workflow = await workflow_service.get(
            workflow_id=workflow_id,
            tenant_id=str(tenant_id),
        )

        if not workflow:
            raise ValueError("Workflow not found.")

        trace.get_current_span().set_attribute("workflow.id", workflow_id)

        # 2. Return the existing result if already completed.
        if workflow.get("status") == WorkflowStatus.COMPLETED.value:
            return {
                "success": True,
                "workflow_id": workflow_id,
                "status": WorkflowStatus.COMPLETED.value,
                "purchase_order": workflow.get("purchase_order"),
                "message": "Purchase order was already created.",
                "idempotent_replay": True,
            }

        allowed_statuses = {
            WorkflowStatus.WAITING_FOR_APPROVAL.value,
            "approved",
        }

        if workflow.get("status") not in allowed_statuses:
            raise ValueError(
                f"Workflow cannot be resumed from status: {workflow.get('status')}"
            )

        approval_id = workflow.get("approval_id")

        if not approval_id:
            raise WorkflowExecutionError("Workflow has no linked approval request.")

        # 3. Retrieve the approved request from MongoDB.
        approval = await approval_service.get_approved_request(
            approval_id=approval_id,
            tenant_id=str(tenant_id),
        )

        if not approval:
            raise ValueError("A valid approved request was not found.")

        # 4. Verify that this approval belongs to this workflow.
        approval_payload = approval.get("payload") or {}

        if approval.get("action") != "create_purchase_order":
            raise WorkflowExecutionError(
                "Approval action does not match this workflow."
            )

        if approval.get("resource") != "purchase_order":
            raise WorkflowExecutionError(
                "Approval resource does not match this workflow."
            )

        if approval_payload.get("workflow_id") != workflow_id:
            raise WorkflowExecutionError("Approval does not belong to this workflow.")

        # Keep the original proposal intact for audit. Legacy pending approvals
        # are intentionally not converted: an older retry may already have
        # committed an order using a different monetary contract.
        proposal = approval_payload.get("purchase_order")
        if not isinstance(proposal, dict):
            proposal = dict(approval_payload)
        stored_proposal = workflow.get("purchase_order")
        try:
            order_arguments = approved_order_arguments(proposal)
            stored_arguments = approved_order_arguments(stored_proposal)
        except ValueError as exc:
            raise WorkflowExecutionError(str(exc)) from exc
        if stored_arguments != order_arguments:
            raise WorkflowExecutionError(
                "Approved proposal does not match the stored purchase proposal."
            )

        # 5. Use a stable key so repeated resume requests cannot
        # create duplicate purchase orders.
        idempotency_key = f"workflow:{workflow_id}:create_purchase_order"

        try:
            result = await tool_executor.execute(
                tool_name="create_purchase_order",
                arguments=order_arguments,
                user=user,
                idempotency_key=idempotency_key,
                verified_approval=approval,
            )

        except Exception as exc:
            # Keep the workflow waiting so a failed operation can be retried.
            raise WorkflowExecutionError(
                f"Purchase order execution failed: {str(exc)}"
            ) from exc

        if not result.get("success"):
            raise WorkflowExecutionError(
                "Purchase order execution did not complete successfully."
            )

        purchase_order = result.get("result")

        if not isinstance(purchase_order, dict):
            raise WorkflowExecutionError(
                "Purchase order service returned an invalid response."
            )

        # 6. Only mark the workflow completed after successful PO creation.
        updated = await workflow_service.transition_terminal(
            workflow_id,
            str(tenant_id),
            expected_statuses=(
                WorkflowStatus.WAITING_FOR_APPROVAL.value,
                WorkflowStatus.APPROVED.value,
            ),
            updates={
                "status": WorkflowStatus.COMPLETED.value,
                "purchase_order_proposal": proposal,
                "purchase_order": purchase_order,
                "purchase_order_id": (
                    purchase_order.get("purchase_order_id")
                    or purchase_order.get("po_id")
                    or purchase_order.get("_id")
                ),
                "approved_by": approval.get("approved_by"),
                "approved_at": approval.get("approved_at"),
                "completed_at": datetime.now(timezone.utc),
                "execution_error": None,
            },
        )

        if not updated:
            # Another request may have already persisted the same idempotent PO.
            latest = await workflow_service.get(
                workflow_id=workflow_id, tenant_id=str(tenant_id)
            )
            if latest and latest.get("status") == WorkflowStatus.COMPLETED.value:
                return {
                    "success": True,
                    "workflow_id": workflow_id,
                    "status": WorkflowStatus.COMPLETED.value,
                    "purchase_order": latest.get("purchase_order"),
                    "message": "Purchase order was already created.",
                    "idempotent_replay": True,
                }
            raise WorkflowExecutionError(
                "Purchase order was created, but workflow status could not be updated. "
                "Retrying with the same workflow ID will reuse the idempotent result."
            )

        return {
            "success": True,
            "workflow_id": workflow_id,
            "status": WorkflowStatus.COMPLETED.value,
            "approval_id": approval_id,
            "purchase_order": purchase_order,
            "message": "Approved purchase order created successfully.",
            "idempotent_replay": result.get("idempotent_replay", False),
        }

    async def _run_agent(
        self,
        *,
        agent_name: str,
        task: str,
        arguments: dict[str, Any],
        user: dict[str, Any],
        workflow_id: str,
        trace_id: str | None,
        step_id: str,
    ):

        agent = agent_registry.get(agent_name)

        if agent is None:
            raise WorkflowExecutionError(f"Agent is not registered: {agent_name}")

        context = AgentContext(
            user=user,
            trace_id=trace_id,
            arguments=arguments,
            metadata={
                "workflow_id": workflow_id,
                "workflow_step": step_id,
            },
        )

        result = await run_instrumented_agent(
            agent, task=task, context=context, source="workflow"
        )

        if not result.success:
            raise WorkflowExecutionError(
                f"{agent_name} failed: {result.error or result.message}"
            )

        return result

    @staticmethod
    def _result_data(result) -> dict[str, Any]:

        data = result.result

        if not isinstance(data, dict):
            raise WorkflowExecutionError("Agent returned an unexpected result format.")

        # ToolExecutor wraps tool responses in {"result": ...}.
        # Unwrap only the known successful wrapper.
        if data.get("success") is True and isinstance(data.get("result"), dict):
            data = data["result"]

        return data

    @staticmethod
    def _completed_steps(
        inventory: dict[str, Any],
        supplier: dict[str, Any],
        proposal: dict[str, Any],
    ) -> list[dict[str, Any]]:

        return [
            {
                "step_id": "inventory_check",
                "agent_name": "inventory_agent",
                "status": StepStatus.COMPLETED.value,
                "output": inventory,
                "error": None,
            },
            {
                "step_id": "supplier_validation",
                "agent_name": "supplier_agent",
                "status": StepStatus.COMPLETED.value,
                "output": supplier,
                "error": None,
            },
            {
                "step_id": "procurement_proposal",
                "agent_name": "procurement_agent",
                "status": StepStatus.COMPLETED.value,
                "output": proposal,
                "error": None,
            },
        ]


workflow_engine = WorkflowEngine()
