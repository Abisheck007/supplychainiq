
import {
  Activity,
  ArrowRight,
  Boxes,
  BrainCircuit,
  ClipboardList,
  Network,
  PackageSearch,
  Truck,
} from "lucide-react";
import { Link } from "react-router-dom";

const modules = [
  {
    title: "Inventory",
    description: "Review stock and warehouse inventory.",
    path: "/inventory",
    icon: Boxes,
  },
  {
    title: "Suppliers",
    description: "Access supplier records and details.",
    path: "/suppliers",
    icon: Truck,
  },
  {
    title: "Procurement",
    description: "Create and manage purchase orders.",
    path: "/procurement",
    icon: PackageSearch,
  },
  {
    title: "AI Copilot",
    description: "Explore the intelligent assistant.",
    path: "/copilot",
    icon: BrainCircuit,
  },
];

export default function DashboardPage() {
  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <span className="eyebrow">OVERVIEW</span>
          <h2>Supply Chain Dashboard</h2>
          <p>
            Monitor operations and access your supply-chain workspace.
          </p>
        </div>
        <div className="live-indicator">
          <span className="status-dot" />
          Application ready
        </div>
      </div>

      <section className="welcome-panel">
        <div className="welcome-copy">
          <span className="welcome-label">SUPPLYCHAINIQ PLATFORM</span>
          <h3>Intelligent operations start here.</h3>
          <p>
            Manage inventory, suppliers, and procurement from one
            workspace. AI-powered capabilities will be connected to
            the existing backend in the next integration steps.
          </p>
          <Link to="/inventory" className="primary-button">
            Explore inventory <ArrowRight size={17} />
          </Link>
        </div>
        <div className="welcome-art" aria-hidden="true">
          <Network size={90} strokeWidth={1.1} />
          <Activity size={33} />
        </div>
      </section>

      <div className="section-heading">
        <div>
          <h3>Workspace modules</h3>
          <p>Choose a module to get started.</p>
        </div>
      </div>

      <section className="module-grid">
        {modules.map(({ title, description, path, icon: Icon }) => (
          <Link className="module-card" to={path} key={path}>
            <div className="module-icon">
              <Icon size={22} />
            </div>
            <h4>{title}</h4>
            <p>{description}</p>
            <span className="module-link">
              Open module <ArrowRight size={15} />
            </span>
          </Link>
        ))}
      </section>

      <section className="section-heading activity-heading">
        <div>
          <h3>Platform integration</h3>
          <p>Frontend foundation status</p>
        </div>
      </section>

      <section className="integration-grid">
        <div className="integration-card">
          <Activity size={20} />
          <div>
            <strong>React frontend</strong>
            <span>Application shell initialized</span>
          </div>
          <span className="status-pill">Ready</span>
        </div>

        <div className="integration-card">
          <ClipboardList size={20} />
          <div>
            <strong>FastAPI integration</strong>
            <span>Actual routes still to be verified</span>
          </div>
          <span className="status-pill status-pending">Pending</span>
        </div>
      </section>
    </div>
  );
}
