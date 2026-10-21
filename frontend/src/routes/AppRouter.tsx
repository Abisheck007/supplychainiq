
import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "../components/layout/AppLayout";
import DashboardPage from "../pages/DashboardPage";
import InventoryPage from "../pages/InventoryPage";
import SuppliersPage from "../pages/SuppliersPage";
import ProcurementPage from "../pages/ProcurementPage";



function ComingSoonPage() {
  return (
    <div className="empty-state">
      <h3>Module not implemented yet</h3>
      <p>
        This workspace will be added in the agentic integration phase.
      </p>
    </div>
  );
}

export default function AppRouter() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="inventory" element={<InventoryPage />} />
        <Route path="suppliers" element={<SuppliersPage />} />
        <Route path="procurement" element={<ProcurementPage />} />

        <Route path="copilot" element={<ComingSoonPage />} />
        <Route path="workflows" element={<ComingSoonPage />} />
        <Route path="approvals" element={<ComingSoonPage />} />
        <Route path="risk" element={<ComingSoonPage />} />
        <Route path="evaluations" element={<ComingSoonPage />} />
        <Route path="costs" element={<ComingSoonPage />} />
        <Route path="observability" element={<ComingSoonPage />} />
        <Route path="settings" element={<ComingSoonPage />} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
