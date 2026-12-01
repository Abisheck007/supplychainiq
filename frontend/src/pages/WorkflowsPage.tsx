
import { useCallback, useEffect, useState } from "react";
import {
  executeWorkflow,
  getWorkflow,
  getWorkflows,
  type PurchaseReplenishmentPayload,
  type WorkflowExecutionResponse,
  type WorkflowRecord,
} from "../services/workflows";

import "./workflows.css";

const initialForm: PurchaseReplenishmentPayload = {
  product_id: "",
  supplier_id: "",
  quantity: 1,
  amount: 0,
};

function formatDate(value?: string) {
  if (!value) return "—";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString();
}

function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase().replaceAll("_", " ");

  return (
    <span className={`workflow-badge status-${status.toLowerCase()}`}>
      {normalized}
    </span>
  );
}

export default function WorkflowsPage() {
  const [form, setForm] = useState(initialForm);

  const [workflows, setWorkflows] = useState<WorkflowRecord[]>([]);
  const [selectedWorkflow, setSelectedWorkflow] =
    useState<WorkflowRecord | null>(null);

  const [executionResult, setExecutionResult] =
    useState<WorkflowExecutionResponse | null>(null);

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);

  const [error, setError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const loadWorkflows = useCallback(async () => {
    try {
      setLoading(true);

      const response = await getWorkflows(50);

      setWorkflows(response.workflows ?? []);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load workflows."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkflows();
  }, [loadWorkflows]);

  function updateField(
    field: keyof PurchaseReplenishmentPayload,
    value: string
  ) {
    setForm((previous) => ({
      ...previous,
      [field]:
        field === "quantity" || field === "amount"
          ? Number(value)
          : value,
    }));
  }

  async function handleExecute(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setError("");
    setSuccessMessage("");
    setExecutionResult(null);

    if (
      !form.product_id.trim() ||
      !form.supplier_id.trim() ||
      !Number.isInteger(form.quantity) ||
      form.quantity <= 0 ||
      !Number.isFinite(form.amount) ||
      form.amount <= 0
    ) {
      setError("Please enter valid product, supplier, quantity and amount details.");
      return;
    }

    try {
      setSubmitting(true);

      const response = await executeWorkflow({
        product_id: form.product_id.trim(),
        supplier_id: form.supplier_id.trim(),
        quantity: form.quantity,
        amount: form.amount,
      });

      setExecutionResult(response);

      setSuccessMessage(
        response.message || "Workflow executed successfully."
      );

      await loadWorkflows();

      const detail = await getWorkflow(response.workflow_id);

      setSelectedWorkflow(detail.workflow);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Workflow execution failed."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleViewWorkflow(workflowId: string) {
    setError("");

    try {
      setDetailLoading(true);

      const response = await getWorkflow(workflowId);

      setSelectedWorkflow(response.workflow);
      setExecutionResult(null);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load workflow details."
      );
    } finally {
      setDetailLoading(false);
    }
  }

  const workflow = selectedWorkflow;

  return (
    <div className="workflows-page">
      <div className="workflows-header">
        <div>
          <h1>Agentic Workflows</h1>
          <p>
            Execute and monitor intelligent supply chain operations.
          </p>
        </div>

        <button
          type="button"
          className="workflow-secondary-button"
          onClick={() => {
            void loadWorkflows();
          }}
          disabled={loading}
        >
          Refresh workflows
        </button>
      </div>

      {error && (
        <div className="workflow-alert workflow-alert-error">
          {error}
        </div>
      )}

      {successMessage && (
        <div className="workflow-alert workflow-alert-success">
          {successMessage}
        </div>
      )}

      <div className="workflow-main-grid">
        <section className="workflow-panel">
          <div className="workflow-panel-heading">
            <div>
              <h2>Purchase Replenishment</h2>
              <p>
                Start an agent-driven procurement workflow.
              </p>
            </div>
          </div>

          <form onSubmit={handleExecute}>
            <div className="workflow-form-grid">
              <label>
                Product ID
                <input
                  value={form.product_id}
                  onChange={(event) =>
                    updateField("product_id", event.target.value)
                  }
                  placeholder="e.g. P1001"
                  required
                />
              </label>

              <label>
                Supplier ID
                <input
                  value={form.supplier_id}
                  onChange={(event) =>
                    updateField("supplier_id", event.target.value)
                  }
                  placeholder="e.g. SUP-1001"
                  required
                />
              </label>

              <label>
                Quantity
                <input
                  type="number"
                  min="1"
                  step="1"
                  value={form.quantity}
                  onChange={(event) =>
                    updateField("quantity", event.target.value)
                  }
                  required
                />
              </label>

              <label>
                Unit price (INR)
                <input
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={form.amount || ""}
                  onChange={(event) =>
                    updateField("amount", event.target.value)
                  }
                  placeholder="Enter unit price"
                  required
                />
              </label>
            </div>

            <button
              type="submit"
              className="workflow-primary-button"
              disabled={submitting}
            >
              {submitting
                ? "Executing workflow..."
                : "Execute Workflow"}
            </button>
          </form>

          <div className="workflow-note">
            The order total is quantity × unit price. Human approval is required
            before the purchase order can be created.
          </div>
        </section>

        <section className="workflow-panel">
          <div className="workflow-panel-heading">
            <div>
              <h2>Execution Result</h2>
              <p>Latest workflow response.</p>
            </div>
          </div>

          {executionResult ? (
            <div className="workflow-result">
              <div className="workflow-result-row">
                <span>Workflow ID</span>
                <strong>{executionResult.workflow_id}</strong>
              </div>

              <div className="workflow-result-row">
                <span>Approval ID</span>
                <strong>{executionResult.approval_id}</strong>
              </div>

              <div className="workflow-result-row">
                <span>Status</span>
                <StatusBadge status={executionResult.status} />
              </div>

              <div className="workflow-result-row">
                <span>Product</span>
                <strong>{executionResult.proposal.product_id}</strong>
              </div>

              <div className="workflow-result-row">
                <span>Supplier</span>
                <strong>{executionResult.proposal.supplier_id}</strong>
              </div>

              <div className="workflow-result-row">
                <span>Quantity</span>
                <strong>{executionResult.proposal.quantity}</strong>
              </div>

              <div className="workflow-result-row">
                <span>Unit price (INR)</span>
                <strong>{executionResult.proposal.unit_price ?? "—"}</strong>
              </div>
              <div className="workflow-result-row">
                <span>Total amount (INR)</span>
                <strong>
                  {executionResult.proposal.total_amount ??
                    "—"}
                </strong>
              </div>

              <p className="workflow-result-message">
                {executionResult.message}
              </p>
            </div>
          ) : (
            <div className="workflow-empty">
              Execute a workflow to see its result here.
            </div>
          )}
        </section>
      </div>

      <section className="workflow-panel workflow-history">
        <div className="workflow-panel-heading">
          <div>
            <h2>Workflow History</h2>
            <p>Previously executed workflows.</p>
          </div>

          <span>{workflows.length} workflows</span>
        </div>

        {loading ? (
          <div className="workflow-empty">
            Loading workflows...
          </div>
        ) : workflows.length === 0 ? (
          <div className="workflow-empty">
            No workflows found. Execute your first workflow above.
          </div>
        ) : (
          <div className="workflow-table-wrapper">
            <table className="workflow-table">
              <thead>
                <tr>
                  <th>Workflow ID</th>
                  <th>Workflow Name</th>
                  <th>Status</th>
                  <th>Approval ID</th>
                  <th>Created At</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {workflows.map((item) => (
                  <tr key={item.workflow_id}>
                    <td>{item.workflow_id}</td>
                    <td>{item.workflow_name}</td>
                    <td>
                      <StatusBadge status={item.status} />
                    </td>
                    <td>{item.approval_id || "—"}</td>
                    <td>{formatDate(item.created_at)}</td>
                    <td>
                      <button
                        type="button"
                        className="workflow-view-button"
                        onClick={() =>
                          void handleViewWorkflow(item.workflow_id)
                        }
                      >
                        View details
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {detailLoading && (
        <div className="workflow-empty">
          Loading workflow details...
        </div>
      )}

      {workflow && !detailLoading && (
        <section className="workflow-panel workflow-details">
          <div className="workflow-panel-heading">
            <div>
              <h2>Workflow Details</h2>
              <p>{workflow.workflow_id}</p>
            </div>

            <StatusBadge status={workflow.status} />
          </div>

          <div className="workflow-steps">
            {workflow.steps?.map((step, index) => (
              <div className="workflow-step" key={step.step_id}>
                <div className="workflow-step-number">
                  {index + 1}
                </div>

                <div className="workflow-step-content">
                  <h3>{step.agent_name}</h3>
                  <p>{step.step_id}</p>

                  <StatusBadge status={step.status} />

                  {step.error && (
                    <p className="workflow-step-error">
                      {step.error}
                    </p>
                  )}

                  {step.output && (
                    <pre>
                      {JSON.stringify(step.output, null, 2)}
                    </pre>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="workflow-result">
            <div className="workflow-result-row">
              <span>Approval ID</span>
              <strong>{workflow.approval_id || "—"}</strong>
            </div>

            <div className="workflow-result-row">
              <span>Approval Status</span>
              <strong>
                {workflow.approval_status || workflow.status}
              </strong>
            </div>

            <div className="workflow-result-row">
              <span>Created At</span>
              <strong>{formatDate(workflow.created_at)}</strong>
            </div>

            <div className="workflow-result-row">
              <span>Updated At</span>
              <strong>{formatDate(workflow.updated_at)}</strong>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
 