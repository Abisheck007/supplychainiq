
import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../services/api";
import "./dashboard.css";

interface DashboardSummary {
  total_products: number;
  total_suppliers: number;
  total_purchase_orders: number;
  total_purchase_order_spend: number;
  currency: string;
}

interface InventoryStatus {
  status: string;
  product_count: number;
  total_quantity: number;
}

interface PurchaseOrder {
  purchase_order_id: string;
  supplier_id: string;
  product_id: string;
  quantity: number;
  amount: number;
  currency: string;
  status: string;
  created_at: string | null;
}

interface DashboardResponse {
  tenant_id: string;
  generated_at: string;
  summary: DashboardSummary;
  inventory_by_status: InventoryStatus[];
  recent_purchase_orders: PurchaseOrder[];
}

const numberFormatter = new Intl.NumberFormat("en-IN");

function formatNumber(value: number): string {
  return numberFormatter.format(value);
}

function formatCurrency(value: number, currency = "INR"): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(value);
}

function formatDate(value?: string | null): string {
  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "—";

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function DashboardPage() {
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const response = await apiRequest<DashboardResponse>(
        "dashboard/summary"
      );

      if (
        !response ||
        !response.summary ||
        !Array.isArray(response.inventory_by_status) ||
        !Array.isArray(response.recent_purchase_orders)
      ) {
        throw new Error(
          "The backend returned an unexpected dashboard response."
        );
      }

      setData(response);
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load dashboard data."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadDashboard();
    }, 0);

    return () => window.clearTimeout(timer);
  }, [loadDashboard, refreshKey]);

  const summary = data?.summary;

  const totalInventoryUnits =
    data?.inventory_by_status.reduce(
      (total, item) => total + item.total_quantity,
      0
    ) ?? 0;

  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <div>
          <span className="dashboard-eyebrow">
            SUPPLY CHAIN OPERATIONS
          </span>
          <h1>Dashboard</h1>
          <p>
            Monitor your inventory, suppliers, and procurement
            activity in one place.
          </p>
        </div>

        <button
          className="dashboard-refresh"
          type="button"
          onClick={() => setRefreshKey((key) => key + 1)}
          disabled={loading}
        >
          {loading ? "Refreshing..." : "Refresh dashboard"}
        </button>
      </header>

      {error && (
        <section className="dashboard-error" role="alert">
          <div>
            <strong>Unable to load dashboard</strong>
            <p>{error}</p>
          </div>

          <button
            type="button"
            onClick={() => setRefreshKey((key) => key + 1)}
            disabled={loading}
          >
            Try again
          </button>
        </section>
      )}

      {loading && !data && (
        <section className="dashboard-loading" aria-live="polite">
          <span className="dashboard-spinner" />
          <p>Loading live supply-chain data...</p>
        </section>
      )}

      {!loading && !error && !data && (
        <section className="dashboard-empty">
          Dashboard data is not available yet.
        </section>
      )}

      {data && (
        <>
          <section className="dashboard-metrics">
            <article className="dashboard-metric">
              <span className="metric-label">Total products</span>
              <strong>
                {formatNumber(summary?.total_products ?? 0)}
              </strong>
              <span className="metric-caption">
                Products tracked in inventory
              </span>
            </article>

            <article className="dashboard-metric">
              <span className="metric-label">Total suppliers</span>
              <strong>
                {formatNumber(summary?.total_suppliers ?? 0)}
              </strong>
              <span className="metric-caption">
                Suppliers in your workspace
              </span>
            </article>

            <article className="dashboard-metric">
              <span className="metric-label">Purchase orders</span>
              <strong>
                {formatNumber(summary?.total_purchase_orders ?? 0)}
              </strong>
              <span className="metric-caption">
                Total recorded orders
              </span>
            </article>

            <article className="dashboard-metric dashboard-metric-spend">
              <span className="metric-label">Purchase-order spend</span>
              <strong>
                {formatCurrency(
                  summary?.total_purchase_order_spend ?? 0,
                  summary?.currency ?? "INR"
                )}
              </strong>
              <span className="metric-caption">
                Total value of recorded orders
              </span>
            </article>
          </section>

          <section className="dashboard-content-grid">
            <article className="dashboard-panel">
              <div className="dashboard-panel-header">
                <div>
                  <h2>Inventory overview</h2>
                  <p>Current quantity and product status</p>
                </div>

                <span className="dashboard-total-pill">
                  {formatNumber(totalInventoryUnits)} units
                </span>
              </div>

              {data.inventory_by_status.length === 0 ? (
                <p className="dashboard-muted">
                  No inventory records found for this workspace.
                </p>
              ) : (
                <div className="inventory-status-list">
                  {data.inventory_by_status.map((item) => (
                    <div
                      className="inventory-status-row"
                      key={item.status}
                    >
                      <div className="inventory-status-indicator">
                        <span
                          className={`status-dot status-${item.status
                            .toLowerCase()
                            .replace(/[^a-z0-9_-]/g, "-")}`}
                        />
                        <span className="inventory-status-name">
                          {item.status}
                        </span>
                      </div>

                      <div className="inventory-status-values">
                        <strong>
                          {formatNumber(item.total_quantity)}
                        </strong>
                        <span>
                          {formatNumber(item.product_count)}{" "}
                          {item.product_count === 1
                            ? "product"
                            : "products"}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </article>

            <article className="dashboard-panel">
              <div className="dashboard-panel-header">
                <div>
                  <h2>Workspace information</h2>
                  <p>Data returned by the backend</p>
                </div>
              </div>

              <dl className="dashboard-info-list">
                <div>
                  <dt>Workspace / tenant</dt>
                  <dd>{data.tenant_id}</dd>
                </div>
                <div>
                  <dt>Reporting currency</dt>
                  <dd>{summary?.currency ?? "INR"}</dd>
                </div>
                <div>
                  <dt>Last data refresh</dt>
                  <dd>{formatDate(data.generated_at)}</dd>
                </div>
              </dl>
            </article>
          </section>

          <section className="dashboard-panel dashboard-orders-panel">
            <div className="dashboard-panel-header">
              <div>
                <h2>Recent purchase orders</h2>
                <p>Your five most recent recorded orders</p>
              </div>

              <span className="dashboard-total-pill">
                {data.recent_purchase_orders.length} records
              </span>
            </div>

            {data.recent_purchase_orders.length === 0 ? (
              <div className="dashboard-empty">
                No purchase orders found for this workspace.
              </div>
            ) : (
              <div className="dashboard-table-wrapper">
                <table className="dashboard-table">
                  <thead>
                    <tr>
                      <th>Order ID</th>
                      <th>Supplier</th>
                      <th>Product</th>
                      <th>Quantity</th>
                      <th>Amount</th>
                      <th>Status</th>
                      <th>Created</th>
                    </tr>
                  </thead>

                  <tbody>
                    {data.recent_purchase_orders.map((order) => (
                      <tr key={order.purchase_order_id}>
                        <td className="dashboard-order-id">
                          {order.purchase_order_id}
                        </td>
                        <td>{order.supplier_id}</td>
                        <td>{order.product_id}</td>
                        <td>{formatNumber(order.quantity)}</td>
                        <td>
                          {formatCurrency(
                            order.amount,
                            order.currency || summary?.currency || "INR"
                          )}
                        </td>
                        <td>
                          <span
                            className={`dashboard-order-status status-${order.status
                              .toLowerCase()
                              .replace(/[^a-z0-9_-]/g, "-")}`}
                          >
                            {order.status}
                          </span>
                        </td>
                        <td>{formatDate(order.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <p className="dashboard-footer-note">
            Dashboard data is loaded from the authenticated backend.
            {loading ? " Refreshing data..." : ""}
          </p>
        </>
      )}
    </main>
  );
}
