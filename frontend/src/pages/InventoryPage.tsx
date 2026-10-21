
import { useState } from "react";
import { executeTool } from "../services/tools";

interface InventoryRecord {
  product_id: string;
  found: boolean;
  quantity: number;
  warehouse: string | null;
  status: string;
}

export default function InventoryPage() {
  const [productId, setProductId] = useState("P1001");
  const [record, setRecord] = useState<InventoryRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function searchInventory(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setRecord(null);

    try {
      const response =
        await executeTool<InventoryRecord>("get_inventory", {
          product_id: productId.trim(),
        });

      if (!response.success) {
        throw new Error("Inventory lookup failed.");
      }

      setRecord(response.result);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load inventory."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="page-container">
      <h1>Inventory</h1>
      <p>Search inventory using a product ID.</p>

      <form onSubmit={searchInventory} className="search-form">
        <label htmlFor="productId">Product ID</label>
        <input
          id="productId"
          value={productId}
          onChange={(event) => setProductId(event.target.value)}
          placeholder="Example: P1001"
          required
        />
        <button type="submit" disabled={loading}>
          {loading ? "Searching..." : "Search inventory"}
        </button>
      </form>

      {error && <p role="alert" className="error-message">{error}</p>}

      {record && (
        <div className="data-card">
          <h2>{record.product_id}</h2>

          {record.found ? (
            <>
              <p>
                <strong>Available quantity:</strong> {record.quantity}
              </p>
              <p>
                <strong>Warehouse:</strong> {record.warehouse ?? "Not specified"}
              </p>
              <p>
                <strong>Status:</strong> {record.status}
              </p>
            </>
          ) : (
            <p>No inventory record was found for this product.</p>
          )}
        </div>
      )}
    </section>
  );
}
