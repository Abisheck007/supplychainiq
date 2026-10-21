
import { useState } from "react";
import { executeTool } from "../services/tools";

interface SupplierRecord {
  found: boolean;
  supplier_id: string;
  name?: string;
  status?: string;
}

export default function SuppliersPage() {
  const [supplierId, setSupplierId] = useState("SUP-1001");
  const [supplier, setSupplier] = useState<SupplierRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function searchSupplier(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setSupplier(null);

    try {
      const response =
        await executeTool<SupplierRecord>("get_supplier", {
          supplier_id: supplierId.trim(),
        });

      if (!response.success) {
        throw new Error("Supplier lookup failed.");
      }

      setSupplier(response.result);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load supplier."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="page-container">
      <h1>Suppliers</h1>
      <p>Search for a supplier by its supplier ID.</p>

      <form onSubmit={searchSupplier} className="search-form">
        <label htmlFor="supplierId">Supplier ID</label>
        <input
          id="supplierId"
          value={supplierId}
          onChange={(event) => setSupplierId(event.target.value)}
          placeholder="Example: SUP-1001"
          required
        />
        <button type="submit" disabled={loading}>
          {loading ? "Searching..." : "Search supplier"}
        </button>
      </form>

      {error && <p role="alert" className="error-message">{error}</p>}

      {supplier && (
        <div className="data-card">
          {supplier.found ? (
            <>
              <h2>{supplier.name ?? supplier.supplier_id}</h2>
              <p>
                <strong>Supplier ID:</strong> {supplier.supplier_id}
              </p>
              <p>
                <strong>Status:</strong> {supplier.status ?? "Not specified"}
              </p>
            </>
          ) : (
            <p>No supplier was found with ID {supplier.supplier_id}.</p>
          )}
        </div>
      )}
    </section>
  );
}
