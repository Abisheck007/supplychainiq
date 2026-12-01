
import { useState, type FormEvent } from "react";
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

  async function searchInventory(event: FormEvent<HTMLFormElement>) {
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
    <section className="inventory-page">
      <header className="inventory-page__header">
        <span className="inventory-page__eyebrow">SUPPLY CHAIN OPERATIONS</span>
        <h1>Inventory</h1>
        <p className="inventory-page__subtitle">
          Search and review inventory for your supply chain.
        </p>
      </header>

      <div className="inventory-panel">
        <h2 className="inventory-panel__title">Inventory search</h2>
        <p className="inventory-panel__description">
          Search inventory by product ID.
        </p>

        <form className="inventory-search" onSubmit={searchInventory}>
          <label htmlFor="inventory-product-id">Product ID</label>

          <div className="inventory-search__controls">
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
          </div>
        </form>

        {error && (
          <p className="inventory-feedback inventory-feedback--error" role="alert">
            {error}
          </p>
        )}

        {loading && (
          <p className="inventory-feedback inventory-feedback--loading" role="status">
            Loading inventory details...
          </p>
        )}
      </div>

      {searched && record && (
        <div className="inventory-result">
          <h2>Inventory details</h2>

          <div className="inventory-result__grid">
            <div className="inventory-result__item">
              <span className="inventory-result__label">Product ID</span>
              <span className="inventory-result__value">{record.product_id}</span>
            </div>

            <div className="inventory-result__item">
              <span className="inventory-result__label">Available quantity</span>
              <span className="inventory-result__value">{record.quantity}</span>
            </div>

            <div className="inventory-result__item">
              <span className="inventory-result__label">Warehouse</span>
              <span className="inventory-result__value">
                {record.warehouse ?? "Not specified"}
              </span>
            </div>

            <div className="inventory-result__item">
              <span className="inventory-result__label">Status</span>
              <span className="inventory-result__value">{record.status}</span>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
