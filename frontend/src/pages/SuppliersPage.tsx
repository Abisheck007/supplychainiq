
import { useCallback, useEffect, useMemo, useState } from "react";
import { apiRequest } from "../services/api";
import "./supplierpage.css";

interface Supplier {
  supplier_id: string;
  name: string;
  contact_email?: string | null;
  contact_phone?: string | null;
  country?: string | null;
  rating?: number | null;
  lead_time_days?: number | null;
  status: string;
}

export default function SuppliersPage() {
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const loadSuppliers = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      // api.ts adds the base URL and Authorization token.
      // Final URL:
      // http://localhost:8000/api/v1/suppliers?limit=100&skip=0
      const data = await apiRequest<Supplier[]>(
        "suppliers?limit=100&skip=0"
      );

      if (!Array.isArray(data)) {
        throw new Error("The backend returned an unexpected supplier response.");
      }

      setSuppliers(data);
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load suppliers."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // Defer the loader to avoid synchronous state updates
    // inside the effect body flagged by the current React lint rule.
    const timer = window.setTimeout(() => {
      void loadSuppliers();
    }, 0);

    return () => window.clearTimeout(timer);
  }, [loadSuppliers, refreshKey]);

  const filteredSuppliers = useMemo(() => {
    const query = search.trim().toLowerCase();

    if (!query) {
      return suppliers;
    }

    return suppliers.filter((supplier) => {
      return (
        (supplier.supplier_id ?? "").toLowerCase().includes(query) ||
        (supplier.name ?? "").toLowerCase().includes(query) ||
        (supplier.country ?? "").toLowerCase().includes(query) ||
        (supplier.status ?? "").toLowerCase().includes(query) ||
        (supplier.contact_email ?? "").toLowerCase().includes(query) ||
        (supplier.contact_phone ?? "").toLowerCase().includes(query)
      );
    });
  }, [suppliers, search]);

  return (
    <section className="page-container">
      <div className="page-header">
        <div>
          <h1>Suppliers</h1>
          <p>Manage and review your supply-chain suppliers.</p>
        </div>

        <button
          type="button"
          onClick={() => setRefreshKey((key) => key + 1)}
          disabled={loading}
        >
          {loading ? "Loading..." : "Refresh"}
        </button>
      </div>

      <div className="data-card">
        <div className="supplier-toolbar">
          <div>
            <h2>Supplier Directory</h2>
            <p>
              {loading
                ? "Loading supplier records..."
                : `${filteredSuppliers.length} supplier${
                    filteredSuppliers.length === 1 ? "" : "s"
                  } found`}
            </p>
          </div>

          <input
            type="search"
            aria-label="Search suppliers"
            placeholder="Search ID, name, country or status..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>

        {error && (
          <div className="error-message" role="alert">
            <p>{error}</p>
            <button
              type="button"
              onClick={() => setRefreshKey((key) => key + 1)}
              disabled={loading}
            >
              Try again
            </button>
          </div>
        )}

        {loading && (
          <p role="status">Fetching suppliers from the backend...</p>
        )}

        {!loading && !error && suppliers.length === 0 && (
          <div className="empty-state">
            <h3>No suppliers available</h3>
            <p>
              No supplier records were returned for your authenticated tenant.
            </p>
          </div>
        )}

        {!loading &&
          !error &&
          suppliers.length > 0 &&
          filteredSuppliers.length === 0 && (
            <div className="empty-state">
              <h3>No matching suppliers</h3>
              <p>Try another supplier ID, name, country or status.</p>
            </div>
          )}

        {!loading && !error && filteredSuppliers.length > 0 && (
          <div className="table-container">
            <table className="supplier-table">
              <thead>
                <tr>
                  <th>Supplier</th>
                  <th>Supplier ID</th>
                  <th>Country</th>
                  <th>Contact</th>
                  <th>Lead time</th>
                  <th>Rating</th>
                  <th>Status</th>
                </tr>
              </thead>

              <tbody>
                {filteredSuppliers.map((supplier) => (
                  <tr key={supplier.supplier_id}>
                    <td>
                      <strong>{supplier.name}</strong>
                    </td>

                    <td>{supplier.supplier_id}</td>
                    <td>{supplier.country ?? "—"}</td>

                    <td>
                      <div>{supplier.contact_email ?? "—"}</div>
                      {supplier.contact_phone && (
                        <small>{supplier.contact_phone}</small>
                      )}
                    </td>

                    <td>
                      {supplier.lead_time_days != null
                        ? `${supplier.lead_time_days} days`
                        : "—"}
                    </td>

                    <td>{supplier.rating ?? "—"}</td>

                    <td>
                      <span
                        className={`supplier-status supplier-status-${(
                          supplier.status || "unknown"
                        )
                          .toLowerCase()
                          .replace(/[^a-z0-9-]/g, "-")}`}
                      >
                        {supplier.status || "Unknown"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
