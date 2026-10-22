
import { useState } from "react";
import { apiRequest } from "../services/api";
import "./inventory.css";

interface InventoryRecord {
  product_id: string;
  quantity: number;
  warehouse: string | null;
  status: string;
}

export default function InventoryPage() {
  const [productId, setProductId] = useState("P1001");
  const [record, setRecord] = useState<InventoryRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [searched, setSearched] = useState(false);

  async function searchInventory(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const id = productId.trim();

    if (!id) {
      setError("Please enter a product ID.");
      return;
    }

    setLoading(true);
    setError("");
    setRecord(null);
    setSearched(false);

    try {
      const result = await apiRequest<InventoryRecord>(
        `inventory/${encodeURIComponent(id)}`
      );

      setRecord(result);
      setSearched(true);
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : "Unable to retrieve inventory.";

      if (message.toLowerCase().includes("product not found")) {
        setError(`No inventory record found for product "${id}".`);
      } else {
        setError(message);
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="page-container">
      <h1>Inventory</h1>
      <p>Search and review inventory for your supply chain.</p>

      <form onSubmit={searchInventory} className="search-form">
        <label htmlFor="inventory-product-id">Product ID</label>

        <input
          id="inventory-product-id"
          value={productId}
          onChange={(event) => setProductId(event.target.value)}
          placeholder="Example: P1001"
          autoComplete="off"
          required
        />

        <button type="submit" disabled={loading}>
          {loading ? "Searching..." : "Search inventory"}
        </button>
      </form>

      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}

      {loading && <p role="status">Loading inventory details...</p>}

      {searched && record && (
        <div className="data-card">
          <h2>Inventory details</h2>

          <p>
            <strong>Product ID:</strong> {record.product_id}
          </p>

          <p>
            <strong>Available quantity:</strong> {record.quantity}
          </p>

          <p>
            <strong>Warehouse:</strong>{" "}
            {record.warehouse ?? "Not specified"}
          </p>

          <p>
            <strong>Status:</strong> {record.status}
          </p>
        </div>
      )}
    </section>
  );
}
