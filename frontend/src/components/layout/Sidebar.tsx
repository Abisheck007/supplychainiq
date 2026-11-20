import {
  Activity,
  Boxes,
  BrainCircuit,
  ClipboardCheck,
  LayoutDashboard,
  Network,
  PackageSearch,
  Settings,
  ShieldAlert,
  Truck,
  Wallet,
  Workflow,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

const navigation = [
  { label: "Dashboard", path: "/dashboard", icon: LayoutDashboard },
  { label: "Inventory", path: "/inventory", icon: Boxes },
  { label: "Suppliers", path: "/suppliers", icon: Truck },
  { label: "Procurement", path: "/procurement", icon: PackageSearch },
  { label: "AI Copilot", path: "/copilot", icon: BrainCircuit },
  { label: "Workflows", path: "/workflows", icon: Workflow },
  { label: "Approvals", path: "/approvals", icon: ClipboardCheck },
  { label: "Risk & Scenarios", path: "/risk", icon: ShieldAlert },
  { label: "Evaluations", path: "/evaluations", icon: Network },
  { label: "Cost Analysis", path: "/costs", icon: Wallet },
  { label: "Observability", path: "/observability", icon: Activity },
];

export default function Sidebar({ open, onClose }: SidebarProps) {
  return (
    <>
      {open && (
        <button
          className="sidebar-overlay"
          aria-label="Close navigation"
          onClick={onClose}
        />
      )}

      <aside className={`sidebar ${open ? "sidebar-open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-icon">
            <Boxes size={23} />
          </div>
          <div>
            <strong>SupplyChainIQ</strong>
            <span>Intelligent Operations</span>
          </div>
          <button
            className="mobile-close"
            onClick={onClose}
            aria-label="Close navigation"
          >
            <X size={20} />
          </button>
        </div>

        <div className="nav-section-label">WORKSPACE</div>

        <nav className="sidebar-nav">
          {navigation.map(({ label, path, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              end={path === "/"}
              onClick={onClose}
              className={({ isActive }: { isActive: boolean }) =>
                `nav-link ${isActive ? "nav-link-active" : ""}`
              }
            >
              <Icon size={18} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <NavLink to="/settings" onClick={onClose} className="nav-link">
            <Settings size={18} />
            <span>Settings</span>
          </NavLink>
          <div className="sidebar-status">
            <span className="status-dot" />
            Frontend initialized
          </div>
        </div>
      </aside>
    </>
  );
}
