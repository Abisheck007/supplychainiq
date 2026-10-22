
import { useCallback, useEffect, useRef, useState } from "react";
import { apiRequest } from "../services/api";
import "./procurement.css";

interface PurchaseOrder {
  purchase_order_id: string;
  supplier_id: string;
  product_id: string;
  quantity: number;
  amount: number;
  currency: string;
  status: string;
  created_at?: string;
  updated_at?: string;
}

interface CreatePurchaseOrderPayload {
  supplier_id: string;
  product_id: string;
  quantity: number;
  amount: number;
}

function getErrorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : "Something went wrong. Please try again.";
}

function formatDate(value?: string): string {
  if (!value) return "—";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString();
}

export default function ProcurementPage() {
  const [supplierId, setSupplierId] = useState("SUP-1001");
  const [productId, setProductId] = useState("P1001");
  const [quantity, setQuantity] = useState("5");
  const [amount, setAmount] = useState("5000");

  const [orders, setOrders] = useState<PurchaseOrder[]>([]);
  const [createdOrder, setCreatedOrder] =
    useState<PurchaseOrder | null>(null);

  const [loadingOrders, setLoadingOrders] = useState(true);
  const [creatingOrder, setCreatingOrder] = useState(false);
  const [error, setError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  // Keep the same key if the user retries a failed request.
  const pendingKey = useRef<string | null>(null);

  const loadOrders = useCallback(async () => {
    setLoadingOrders(true);
    setError("");

    try {
      const data = await apiRequest<PurchaseOrder[]>(
        "procurement/purchase-orders?limit=100&skip=0"
      );

      if (!Array.isArray(data)) {
        throw new Error(
          "The procurement API returned an unexpected response."
        );
      }

      setOrders(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoadingOrders(false);
    }
  }, []);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  async function createOrder(
    event: React.FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setError("");
    setSuccessMessage("");
    setCreatedOrder(null);

    const parsedQuantity = Number(quantity);
    const parsedAmount = Number(amount);

    if (!Number.isInteger(parsedQuantity) || parsedQuantity <= 0) {
      setError("Quantity must be a positive whole number.");
      return;
    }

    if (!Number.isFinite(parsedAmount) || parsedAmount <= 0) {
      setError("Amount must be greater than zero.");
      return;
    }

    if (!pendingKey.current) {
      pendingKey.current = crypto.randomUUID();
    }

    const payload: CreatePurchaseOrderPayload = {
      supplier_id: supplierId.trim(),
      product_id: productId.trim(),
      quantity: parsedQuantity,
      amount: parsedAmount,
    };

    setCreatingOrder(true);

    try {
      const order = await apiRequest<PurchaseOrder>(
        "procurement/purchase-orders",
        {
          method: "POST",
          body: JSON.stringify(payload),
          idempotencyKey: pendingKey.current,
        }
      );

      setCreatedOrder(order);
      setSuccessMessage(
        `Purchase order ${order.purchase_order_id} was created successfully.`
      );

      // The POST succeeded, so this submission is complete.
      pendingKey.current = null;

      // Refresh the list to show the newly created order.
      await loadOrders();
    } catch (err) {
      // Keep the same idempotency key for a safe retry.
      setError(getErrorMessage(err));
    } finally {
      setCreatingOrder(false);
    }
  }

  return (
    <section className="procurement-page">
      <div className="procurement-header">
        <div>
          <span className="procurement-eyebrow">
            SUPPLY CHAIN OPERATIONS
          </span>
          <h1>Procurement</h1>
          <p>
            Create purchase orders and review your procurement activity.
          </p>
        </div>

        <button
          type="button"
          className="procurement-button procurement-button-secondary"
          onClick={() => void loadOrders()}
          disabled={loadingOrders || creatingOrder}
        >
          {loadingOrders ? "Refreshing..." : "Refresh orders"}
        </button>
      </div>

      <div className="procurement-grid">
        <section className="procurement-panel">
          <div className="procurement-panel-heading">
            <h2>Create purchase order</h2>
            <p>Enter the supplier, product, quantity and total amount.</p>
          </div>

          <form
            className="procurement-form"
            onSubmit={createOrder}
          >
            <div className="procurement-field">
              <label htmlFor="poSupplier">Supplier ID</label>
              <input
                id="poSupplier"
                value={supplierId}
                onChange={(event) =>
                  setSupplierId(event.target.value)
                }
                placeholder="Example: SUP-1001"
                required
                disabled={creatingOrder}
              />
            </div>

            <div className="procurement-field">
              <label htmlFor="poProduct">Product ID</label>
              <input
                id="poProduct"
                value={productId}
                onChange={(event) =>
                  setProductId(event.target.value)
                }
                placeholder="Example: P1001"
                required
                disabled={creatingOrder}
              />
            </div>

            <div className="procurement-form-row">
              <div className="procurement-field">
                <label htmlFor="poQuantity">Quantity</label>
                <input
                  id="poQuantity"
                  type="number"
                  min="1"
                  step="1"
                  value={quantity}
                  onChange={(event) =>
                    setQuantity(event.target.value)
                  }
                  required
                  disabled={creatingOrder}
                />
              </div>

              <div className="procurement-field">
                <label htmlFor="poAmount">Total amount (INR)</label>
                <input
                  id="poAmount"
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={amount}
                  onChange={(event) =>
                    setAmount(event.target.value)
                  }
                  required
                  disabled={creatingOrder}
                />
              </div>
            </div>

            <button
              type="submit"
              className="procurement-button procurement-button-primary"
              disabled={creatingOrder}
            >
              {creatingOrder
                ? "Creating purchase order..."
                : "Create purchase order"}
            </button>
          </form>

          {error && (
            <div className="procurement-alert procurement-alert-error" role="alert">
              <strong>Request failed</strong>
              <p>{error}</p>
            </div>
          )}

          {successMessage && (
            <div
              className="procurement-alert procurement-alert-success"
              role="status"
            >
              <strong>Success</strong>
              <p>{successMessage}</p>
            </div>
          )}

          {createdOrder && (
            <div className="procurement-created-order">
              <h3>Purchase order details</h3>
              <p>
                <strong>Order ID:</strong>{" "}
                {createdOrder.purchase_order_id}
              </p>
              <p>
                <strong>Supplier:</strong> {createdOrder.supplier_id}
              </p>
              <p>
                <strong>Product:</strong> {createdOrder.product_id}
              </p>
              <p>
                <strong>Quantity:</strong> {createdOrder.quantity}
              </p>
              <p>
                <strong>Total:</strong>{" "}
                {createdOrder.currency}{" "}
                {Number(createdOrder.amount).toLocaleString("en-IN")}
              </p>
              <p>
                <strong>Status:</strong> {createdOrder.status}
              </p>
            </div>
          )}
        </section>

        <section className="procurement-panel procurement-orders-panel">
          <div className="procurement-panel-heading">
            <h2>Purchase orders</h2>
            <p>
              {loadingOrders
                ? "Loading orders..."
                : `${orders.length} order${orders.length === 1 ? "" : "s"} found`}
            </p>
          </div>

          {loadingOrders && orders.length === 0 ? (
            <div className="procurement-empty-state">
              Loading purchase orders...
            </div>
          ) : orders.length === 0 ? (
            <div className="procurement-empty-state">
              <h3>No purchase orders found</h3>
              <p>Create a purchase order using the form.</p>
            </div>
          ) : (
            <div className="procurement-table-wrapper">
              <table className="procurement-table">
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
                  {orders.map((order) => (
                    <tr key={order.purchase_order_id}>
                      <td className="procurement-order-id">
                        {order.purchase_order_id}
                      </td>
                      <td>{order.supplier_id}</td>
                      <td>{order.product_id}</td>
                      <td>{order.quantity}</td>
                      <td>
                        {order.currency}{" "}
                        {Number(order.amount).toLocaleString("en-IN")}
                      </td>
                      <td>
                        <span className="procurement-status">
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
      </div>
    </section>
  );
}
