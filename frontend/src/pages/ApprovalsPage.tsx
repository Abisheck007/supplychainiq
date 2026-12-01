
import { useCallback, useEffect, useMemo, useState } from "react";

import {
  approveRequest,
  getApprovals,
  rejectRequest,
  type ApprovalRequest,
} from "../services/api";

import { getWorkflow, resumeWorkflow, type WorkflowRecord } from "../services/workflows";

import "./approvals.css";

const PAGE_SIZE = 10;

type StatusFilter = "all" | "pending" | "approved" | "rejected";

function getWorkflowId(approval: ApprovalRequest): string | null {
  const payload = approval.payload;

  if (!payload || typeof payload !== "object") {
    return null;
  }

  const workflowId = payload.workflow_id;

  return typeof workflowId === "string" && workflowId.trim()
    ? workflowId
    : null;
}
function isLegacyPurchaseProposal(approval: ApprovalRequest): boolean {
  if (approval.action !== "create_purchase_order" || !getWorkflowId(approval)) return false;
  const nested = approval.payload.purchase_order;
  const proposal = nested && typeof nested === "object"
    ? nested as Record<string, unknown> : approval.payload;
  return proposal.pricing_version !== 2;
}

export default function ApprovalsPage() {
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [activeFilter, setActiveFilter] = useState<StatusFilter>("all");
  const [search, setSearch] = useState("");

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [comments, setComments] = useState<Record<string, string>>({});
  const [processingId, setProcessingId] = useState<string | null>(null);
  const [workflowStates, setWorkflowStates] = useState<Record<string, WorkflowRecord | null>>({});

  useEffect(() => {
    let cancelled = false;
    setWorkflowStates({});
    const ids = [...new Set(approvals.filter(a => a.status === "approved")
      .map(getWorkflowId).filter((id): id is string => id !== null))];
    void Promise.all(ids.map(async (id) => {
      try {
        const response = await getWorkflow(id);
        return [id, response.workflow] as const;
      } catch {
        return [id, null] as const;
      }
    })).then(entries => {
      if (!cancelled) setWorkflowStates(Object.fromEntries(entries));
    });
    return () => { cancelled = true; };
  }, [approvals]);

  const [page, setPage] = useState(0);
  const [hasNextPage, setHasNextPage] = useState(false);

  // ============================================================
  // LOAD APPROVALS
  // ============================================================

  const loadApprovals = useCallback(
    async (requestedPage: number = 0) => {
      try {
        const response = await getApprovals({
          status: activeFilter === "all" ? undefined : activeFilter,
          limit: PAGE_SIZE,
          skip: requestedPage * PAGE_SIZE,
        });

        const records = response.approvals ?? [];

        setApprovals(records);
        setHasNextPage(records.length === PAGE_SIZE);
        setPage(requestedPage);
        setError("");
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Unable to load approval requests."
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [activeFilter]
  );

  // ============================================================
  // INITIAL LOAD AND FILTER CHANGE
  // ============================================================

  useEffect(() => {
    let cancelled = false;

    const fetchData = async () => {
      try {
        const response = await getApprovals({
          status: activeFilter === "all" ? undefined : activeFilter,
          limit: PAGE_SIZE,
          skip: 0,
        });

        if (cancelled) return;

        const records = response.approvals ?? [];

        setApprovals(records);
        setHasNextPage(records.length === PAGE_SIZE);
        setPage(0);
        setError("");
      } catch (err) {
        if (cancelled) return;

        setError(
          err instanceof Error
            ? err.message
            : "Unable to load approval requests."
        );
      } finally {
        if (!cancelled) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    };

    void fetchData();

    return () => {
      cancelled = true;
    };
  }, [activeFilter]);

  // ============================================================
  // APPROVAL STATISTICS
  // ============================================================

  const stats = useMemo(() => {
    return {
      total: approvals.length,
      pending: approvals.filter(
        (item) => item.status === "pending"
      ).length,
      approved: approvals.filter(
        (item) => item.status === "approved"
      ).length,
      rejected: approvals.filter(
        (item) => item.status === "rejected"
      ).length,
    };
  }, [approvals]);

  // ============================================================
  // SEARCH
  // ============================================================

  const filteredApprovals = useMemo(() => {
    const query = search.trim().toLowerCase();

    if (!query) return approvals;

    return approvals.filter((item) =>
      [
        item.action,
        item.resource,
        item.reason,
        item.required_role,
        item.status,
        item.requested_by,
        item.requested_by_role,
        item._id,
        item.approval_comment,
        item.rejection_comment,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase()
        .includes(query)
    );
  }, [approvals, search]);

  // ============================================================
  // FILTER CHANGE
  // ============================================================

  const handleFilterChange = (filter: StatusFilter) => {
    if (filter === activeFilter) return;

    setActiveFilter(filter);
    setSearch("");
    setPage(0);
    setLoading(true);
    setError("");
    setSuccess("");
  };

  // ============================================================
  // APPROVE / REJECT
  // ============================================================

  const handleDecision = async (
    approval: ApprovalRequest,
    decision: "approve" | "reject"
  ) => {
    if (decision === "approve" && isLegacyPurchaseProposal(approval)) {
      setError("This historical purchase proposal requires monetary reconciliation before approval.");
      return;
    }
    const comment = comments[approval._id]?.trim() ?? "";

    if (decision === "reject" && !comment) {
      setError("Please enter a reason before rejecting this request.");
      return;
    }

    const confirmed = window.confirm(
      `Are you sure you want to ${decision} this approval request?`
    );

    if (!confirmed) return;

    setProcessingId(approval._id);
    setError("");
    setSuccess("");

    let resumeFailure = "";
    try {
      if (decision === "approve") {
        await approveRequest(approval._id, comment);

        const workflowId = getWorkflowId(approval);

        if (workflowId) {
          try {
            const result = await resumeWorkflow(workflowId);

            const purchaseOrderId = result.purchase_order?.purchase_order_id;

            setSuccess(
              purchaseOrderId
                ? `Approval successful! Purchase Order ${purchaseOrderId} created successfully. Workflow status: ${result.status}.`
                : `Approval successful! Workflow status: ${result.status}. No purchase order was returned yet.`
            );
          } catch (resumeError) {
            resumeFailure = `Approval was successful, but the workflow could not resume: ${
                resumeError instanceof Error
                  ? resumeError.message
                  : "Unknown error"
              }. Check workflow history before retrying from this approval request.`;
          }
        } else {
          setSuccess("Approval request approved successfully.");
        }
      } else {
        await rejectRequest(approval._id, comment);
        setSuccess("Approval request rejected successfully.");
      }

      setComments((previous) => ({
        ...previous,
        [approval._id]: "",
      }));

      await loadApprovals(page);
      if (resumeFailure) setError(resumeFailure);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : `Unable to ${decision} this request.`
      );
    } finally {
      setProcessingId(null);
    }
  };

  const handleResumeWorkflow = async (approval: ApprovalRequest) => {
    if (approval.status !== "approved") return;

    const workflowId = getWorkflowId(approval);

    if (!workflowId || isLegacyPurchaseProposal(approval)) return;
    const current = workflowStates[workflowId];
    if (!current || !["approved", "waiting_for_approval"].includes(current.status)) return;

    const confirmed = window.confirm(
      "Resume this approved workflow? Only retry if it did not finish after approval."
    );

    if (!confirmed) return;

    setProcessingId(approval._id);
    setError("");
    setSuccess("");

    try {
      const result = await resumeWorkflow(workflowId);

      const purchaseOrderId = result.purchase_order?.purchase_order_id;

      setSuccess(
        purchaseOrderId
          ? `Purchase Order ${purchaseOrderId} is available. Workflow status: ${result.status}.`
          : `Workflow resumed. Current status: ${result.status}. No purchase order was returned yet.`
      );

      await loadApprovals(page);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to resume the approved workflow."
      );
    } finally {
      setProcessingId(null);
    }
  };

  // ============================================================
  // DATE FORMATTING
  // ============================================================

  const formatDate = (value?: string) => {
    if (!value) return "—";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
      ? value
      : date.toLocaleString();
  };

  // ============================================================
  // PAYLOAD FORMATTING
  // ============================================================

  const formatPayload = (
    payload?: Record<string, unknown>
  ) => {
    if (!payload || Object.keys(payload).length === 0) {
      return "No additional details";
    }

    return Object.entries(payload)
      .map(([key, value]) => {
        const formattedValue =
          typeof value === "object" && value !== null
            ? JSON.stringify(value)
            : String(value);

        if (payload.pricing_version === 2 && key === "amount") return null;
        const label = payload.pricing_version === 2 && key === "unit_price" ? "unit price (INR)"
          : payload.pricing_version === 2 && key === "total_amount" ? "total amount (INR)"
          : key.replaceAll("_", " ");
        return `${label}: ${formattedValue}`;
      })
      .filter((entry) => entry !== null)
      .join(" · ");
  };

  // ============================================================
  // DECISION DETAILS
  // ============================================================

  const getDecisionDetails = (approval: ApprovalRequest) => {
    if (approval.status === "approved") {
      return {
        person: approval.approved_by,
        date: approval.approved_at,
        comment: approval.approval_comment,
      };
    }

    if (approval.status === "rejected") {
      return {
        person: approval.rejected_by,
        date: approval.rejected_at,
        comment: approval.rejection_comment,
      };
    }

    return null;
  };

  // ============================================================
  // RENDER
  // ============================================================

  return (
    <main className="approvals-page">

      {/* Page Heading */}

      <section className="approvals-heading">
        <div>
          <span className="approvals-eyebrow">
            SUPPLY CHAIN OPERATIONS
          </span>

          <h1>Approvals</h1>

          <p>
            Review pending requests and track your approval history.
          </p>
        </div>

        <button
          className="approval-refresh-button"
          onClick={() => {
            setRefreshing(true);
            setError("");
            void loadApprovals(page);
          }}
          disabled={refreshing || loading}
        >
          {refreshing ? "Refreshing..." : "↻ Refresh"}
        </button>
      </section>

      {/* Statistics */}

      <section className="approval-stats">
        <div className="approval-stat-card">
          <span>Requests on this page</span>
          <strong>{stats.total}</strong>
          <small>Records currently loaded</small>
        </div>

        <div className="approval-stat-card">
          <span>Pending</span>
          <strong>{stats.pending}</strong>
          <small>Awaiting review</small>
        </div>

        <div className="approval-stat-card">
          <span>Approved</span>
          <strong>{stats.approved}</strong>
          <small>Successfully approved</small>
        </div>

        <div className="approval-stat-card">
          <span>Rejected</span>
          <strong>{stats.rejected}</strong>
          <small>Rejected requests</small>
        </div>
      </section>

      {/* Notifications */}

      {error && (
        <div
          className="approval-alert approval-alert-error"
          role="alert"
        >
          {error}
        </div>
      )}

      {success && (
        <div
          className="approval-alert approval-alert-success"
          role="status"
        >
          {success}
        </div>
      )}

      {/* Approval History */}

      <section className="approval-list-card">

        <div className="approval-list-heading">
          <div>
            <h2>Approval history</h2>
            <p>
              Browse, search and manage approval requests.
            </p>
          </div>

          <input
            type="search"
            className="approval-search"
            placeholder="Search requests..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>

        {/* Status Filters */}

        <div className="approval-filters">
          {(
            ["all", "pending", "approved", "rejected"] as StatusFilter[]
          ).map((filter) => (
            <button
              key={filter}
              className={`approval-filter-button ${
                activeFilter === filter ? "active" : ""
              }`}
              onClick={() => handleFilterChange(filter)}
            >
              {filter === "all"
                ? "All requests"
                : filter.charAt(0).toUpperCase() + filter.slice(1)}
            </button>
          ))}
        </div>

        {/* Loading */}

        {loading ? (
          <div className="approval-empty-state">
            Loading approval requests...
          </div>
        ) : filteredApprovals.length === 0 ? (
          <div className="approval-empty-state">
            <h3>No approval requests found</h3>

            <p>
              {search
                ? "Try another search term."
                : `There are no ${
                    activeFilter === "all" ? "" : activeFilter
                  } requests to display.`}
            </p>
          </div>
        ) : (
          <>
            {/* Approval Table */}

            <div className="approval-table-wrapper">
              <table className="approval-table">

                <thead>
                  <tr>
                    <th>REQUEST</th>
                    <th>RESOURCE</th>
                    <th>REQUESTED BY</th>
                    <th>REQUIRED ROLE</th>
                    <th>STATUS</th>
                    <th>CREATED</th>
                    <th>DECISION DETAILS</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredApprovals.map((approval) => {
                    const isPending =
                      approval.status === "pending";

                    const isProcessing =
                      processingId === approval._id;

                    const decision =
                      getDecisionDetails(approval);

                    return (
                      <tr key={approval._id}>

                        <td>
                          <strong>{approval.action}</strong>

                          <small className="approval-id">
                            ID: {approval._id}
                          </small>

                          <small>{approval.reason}</small>

                          {Object.keys(
                            approval.payload ?? {}
                          ).length > 0 && (
                            <details className="approval-payload">
                              <summary>
                                View request details
                              </summary>

                              <p>
                                {formatPayload(approval.payload)}
                              </p>
                            </details>
                          )}

                          {isLegacyPurchaseProposal(approval) && isPending && (
                            <p>Historical pricing: review and reconcile before approval.</p>
                          )}
                          {/* Actions only for pending requests */}

                          {isPending && (
                            <div className="approval-row-actions">

                              <textarea
                                placeholder="Add a review comment..."
                                value={
                                  comments[approval._id] ?? ""
                                }
                                onChange={(event) =>
                                  setComments((previous) => ({
                                    ...previous,
                                    [approval._id]: event.target.value,
                                  }))
                                }
                                disabled={isProcessing}
                                rows={2}
                              />

                              <div className="approval-action-buttons">

                                <button
                                  className="approval-approve-button"
                                  onClick={() =>
                                    void handleDecision(
                                      approval,
                                      "approve"
                                    )
                                  }
                                  disabled={isProcessing || isLegacyPurchaseProposal(approval)}
                                >
                                  {isProcessing
                                    ? "Processing..."
                                    : "Approve"}
                                </button>

                                <button
                                  className="approval-reject-button"
                                  onClick={() =>
                                    void handleDecision(
                                      approval,
                                      "reject"
                                    )
                                  }
                                  disabled={isProcessing}
                                >
                                  {isProcessing
                                    ? "Processing..."
                                    : "Reject"}
                                </button>

                              </div>
                            </div>
                          )}

                          {/* Resolve linked workflow state from the server, not the approval status. */}
                          {approval.status === "approved" && getWorkflowId(approval) && (() => {
                            const linked = workflowStates[getWorkflowId(approval)!];
                            if (linked?.status === "completed") {
                              return <p>Workflow completed · Purchase order: {linked.purchase_order_id || linked.purchase_order?.purchase_order_id || "—"}</p>;
                            }
                            if (isLegacyPurchaseProposal(approval)) {
                              return <p>Historical pricing: reconcile this proposal before resumption.</p>;
                            }
                            if (!linked) return <p>{linked === null ? "Workflow status unavailable. Refresh to verify before resuming." : "Checking workflow status…"}</p>;
                            if (!["approved", "waiting_for_approval"].includes(linked.status)) return <p>Workflow status: {linked.status}</p>;
                            return (
                              <div className="approval-row-actions">
                                <button type="button" className="approval-approve-button"
                                  onClick={() => void handleResumeWorkflow(approval)}
                                  disabled={isProcessing}
                                  title="Use this if the workflow did not finish after approval.">
                                  {isProcessing ? "Resuming..." : "Resume workflow"}
                                </button>
                              </div>
                            );
                          })()}
                        </td>

                        <td>
                          {approval.resource || "—"}
                        </td>

                        <td>
                          {approval.requested_by_role || "—"}
                          <small>
                            {approval.requested_by || "—"}
                          </small>
                        </td>

                        <td>
                          {approval.required_role || "—"}
                        </td>

                        <td>
                          <span
                            className={`approval-status approval-status-${approval.status}`}
                          >
                            {approval.status}
                          </span>
                        </td>

                        <td>
                          {formatDate(approval.created_at)}
                        </td>

                        <td>
                          {decision ? (
                            <>
                              <strong>
                                {decision.person || "Decision recorded"}
                              </strong>

                              <small>
                                {formatDate(decision.date)}
                              </small>

                              {decision.comment && (
                                <small className="approval-decision-comment">
                                  {decision.comment}
                                </small>
                              )}
                            </>
                          ) : (
                            <span className="approval-no-decision">
                              Awaiting decision
                            </span>
                          )}
                        </td>

                      </tr>
                    );
                  })}
                </tbody>

              </table>
            </div>

            {/* Pagination */}

            <div className="approval-pagination">

              <span>
                Page {page + 1} · {filteredApprovals.length} displayed
              </span>

              <div>
                <button
                  onClick={() => {
                    setLoading(true);
                    void loadApprovals(page - 1);
                  }}
                  disabled={page === 0 || loading}
                >
                  Previous
                </button>

                <button
                  onClick={() => {
                    setLoading(true);
                    void loadApprovals(page + 1);
                  }}
                  disabled={!hasNextPage || loading}
                >
                  Next
                </button>
              </div>

            </div>
          </>
        )}

      </section>
    </main>
  );
}
