
import { Navigate, Route, Routes } from "react-router-dom";

import AppLayout from "../components/layout/AppLayout";
import DashboardPage from "../pages/DashboardPage";
import InventoryPage from "../pages/InventoryPage";
import SuppliersPage from "../pages/SuppliersPage";
import ProcurementPage from "../pages/ProcurementPage";
import ApprovalsPage from "../pages/ApprovalsPage";
import LoginPage from "../pages/LoginPage";
import RiskAnalysisPage from "../pages/RiskAnalysisPage";
import CopilotPage from "../pages/CopilotPage";
import WorkflowsPage from "../pages/WorkflowsPage";
import CostAnalysisPage from "../pages/CostAnalysisPage";
import EvaluationsPage from "../pages/EvaluationsPage";
import ObservabilityPage from "../pages/ObservabilityPage";
import SettingsPage from "../pages/SettingsPage";

function RequireAuth({ children }: { children: React.ReactNode }) {
  const token = localStorage.getItem("access_token");

  if (!token) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
}

export default function AppRouter() {
  const token = localStorage.getItem("access_token");

  return (
    <Routes>
      <Route
        path="/login"
        element={
          token
            ? <Navigate to="/dashboard" replace />
            : <LoginPage />
        }
      />

      <Route
        element={
          <RequireAuth>
            <AppLayout />
          </RequireAuth>
        }
      >
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/inventory" element={<InventoryPage />} />
        <Route path="/suppliers" element={<SuppliersPage />} />
        <Route path="/procurement" element={<ProcurementPage />} />

        <Route path="/copilot" element={<CopilotPage />} />
        <Route path="/workflows" element={<WorkflowsPage />} />
        
        <Route path="/approvals" element={<ApprovalsPage />} />
        <Route path="/risk" element={<RiskAnalysisPage />} />
        <Route path="/evaluations" element={<EvaluationsPage />} />
        <Route path="/costs" element={<CostAnalysisPage />} />
        <Route path="/observability" element={<ObservabilityPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
