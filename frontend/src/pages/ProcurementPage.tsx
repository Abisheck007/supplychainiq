
import { useRef, useState } from "react";
import { executeTool } from "../services/tools";

interface PurchaseOrder {
  purchase_order_id: string;
  supplier_id: string;
  product_id: string;
  quantity: number;
  amount: number;
  currency: string;
  status: string;
}

export default function ProcurementPage() {
  const [supplierId, setSupplierId] = useState("SUP-1001");
  const [productId, setProductId] = useState("P1001");
  const [quantity, setQuantity] = useState("5");
  const [amount, setAmount] = useState("5000");
  const [order, setOrder] = useState<PurchaseOrder | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Reuse this key when retrying the same submission after a failure.
  const pendingKey = useRef<string | null>(null);

  async function createOrder(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setOrder(null);

    if (!pendingKey.current) {
      pendingKey.current = crypto.randomUUID();
    }

    try {
      const response =
        await executeTool<PurchaseOrder>(
          "create_purchase_order",
          {
            supplier_id: supplierId.trim(),
            product_id: productId.trim(),
            quantity: Number(quantity),
            amount: Number(amount),
          },
          pendingKey.current
        );

      if (!response.success) {
        throw new Error("Purchase order creation failed.");
      }

      setOrder(response.result);
      pendingKey.current = null;
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to create purchase order."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="page-container">
      <h1>Procurement</h1>
      <p>Create a purchase order using a supplier and product ID.</p>

      <form onSubmit={createOrder} className="search-form">
        <label htmlFor="poSupplier">Supplier ID</label>
        <input
          id="poSupplier"
          value={supplierId}
          onChange={(event) => setSupplierId(event.target.value)}
          required
        />

        <label htmlFor="poProduct">Product ID</label>
        <input
          id="poProduct"
          value={productId}
          onChange={(event) => setProductId(event.target.value)}
          required
        />

        <label htmlFor="poQuantity">Quantity</label>
        <input
          id="poQuantity"
          type="number"
          min="1"
          step="1"
          value={quantity}
          onChange={(event) => setQuantity(event.target.value)}
          required
        />

        <label htmlFor="poAmount">Total amount (INR)</label>
        <input
          id="poAmount"
          type="number"
          min="0.01"
          step="0.01"
          value={amount}
          onChange={(event) => setAmount(event.target.value)}
          required
        />

        <button type="submit" disabled={loading}>
          {loading ? "Creating..." : "Create purchase order"}
        </button>
      </form>

      {error && (
        <p role="alert" className="error-message">
          {error}
        </p>
      )}

      {order && (
        <div className="data-card">
          <h2>Purchase order created</h2>
          <p>
            <strong>Order ID:</strong> {order.purchase_order_id}
          </p>
          <p>
            <strong>Supplier:</strong> {order.supplier_id}
          </p>
          <p>
            <strong>Product:</strong> {order.product_id}
          </p>
          <p>
            <strong>Quantity:</strong> {order.quantity}
          </p>
          <p>
            <strong>Amount:</strong> {order.currency} {order.amount}
          </p>
          <p>
            <strong>Status:</strong> {order.status}
          </p>
        </div>
      )}
    </section>
  );
}
