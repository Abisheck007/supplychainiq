
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Boxes, Eye, EyeOff, LockKeyhole, Mail, Building2 } from "lucide-react";
import { login } from "../services/auth";
import "./LoginPage.css";

export default function LoginPage() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [tenantId, setTenantId] = useState(
    import.meta.env.VITE_TENANT_ID ?? ""
  );
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    if (!email.trim() || !password || !tenantId.trim()) {
      setError("Enter your email, password, and tenant ID.");
      return;
    }

    setLoading(true);

    
try {
  // Remove a possibly expired token before attempting a new login.
  localStorage.removeItem("access_token");

  await login({
    email: email.trim(),
    password,
    tenant_id: tenantId.trim(),
  });

  // Navigate only after successful backend authentication.
  navigate("/dashboard", { replace: true });
} catch (err) {
  setError(
    err instanceof Error
      ? err.message
      : "Unable to sign in. Please try again."
  );
} finally {
  setLoading(false);
}

  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="login-brand">
          <span className="login-logo">
            <Boxes size={28} />
          </span>
          <div>
            <h1>SupplyChainIQ</h1>
            <p>Intelligent Operations</p>
          </div>
        </div>

        <div className="login-heading">
          <span>WELCOME BACK</span>
          <h2>Sign in to your workspace</h2>
          <p>
            Access your supply-chain operations, inventory, and
            procurement workspace.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="login-form">
          <label htmlFor="login-email">Work email</label>
          <div className="login-input-wrap">
            <Mail size={18} aria-hidden="true" />
            <input
              id="login-email"
              type="email"
              placeholder="you@company.com"
              autoComplete="username"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </div>

          <label htmlFor="login-tenant">Tenant ID</label>
          <div className="login-input-wrap">
            <Building2 size={18} aria-hidden="true" />
            <input
              id="login-tenant"
              type="text"
              placeholder="Your organization tenant ID"
              autoComplete="organization"
              value={tenantId}
              onChange={(event) => setTenantId(event.target.value)}
              required
            />
          </div>

          <label htmlFor="login-password">Password</label>
          <div className="login-input-wrap password-input-wrap">
            <LockKeyhole size={18} aria-hidden="true" />
            <input
              id="login-password"
              type={showPassword ? "text" : "password"}
              placeholder="Enter your password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
            <button
              type="button"
              className="password-toggle"
              aria-label={showPassword ? "Hide password" : "Show password"}
              onClick={() => setShowPassword((value) => !value)}
            >
              {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>

          {error && (
            <div className="login-error" role="alert">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="login-submit"
            disabled={loading}
          >
            {loading ? "Signing in..." : "Sign in to SupplyChainIQ"}
          </button>
        </form>

        <p className="login-footer">
          Secure access · Enterprise Supply Chain Intelligence
        </p>
      </section>
    </main>
  );
}
