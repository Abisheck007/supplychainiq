
import { useCallback, useEffect, useState, type FormEvent } from "react";

import {
  changePassword,
  getSettings,
  type AppSettings,
} from "../services/settings";
import "./settings.css";

export default function SettingsPage() {
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordSaving, setPasswordSaving] = useState(false);
  const [passwordMessage, setPasswordMessage] = useState("");
  const [passwordError, setPasswordError] = useState("");

  const loadSettings = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const response = await getSettings();
      setSettings(response);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Unable to load settings."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadSettings();
    }, 0);

    return () => window.clearTimeout(timer);
  }, [loadSettings, refreshKey]);

  async function handleChangePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPasswordError("");
    setPasswordMessage("");

    if (!currentPassword.trim() || !newPassword) {
      setPasswordError("Enter your current password and a new password.");
      return;
    }

    if (newPassword.length < 8) {
      setPasswordError("The new password must be at least 8 characters long.");
      return;
    }

    setPasswordSaving(true);

    try {
      const response = await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });

      setPasswordMessage(response.message);
      setCurrentPassword("");
      setNewPassword("");
    } catch (err: unknown) {
      setPasswordError(
        err instanceof Error ? err.message : "Unable to change password."
      );
    } finally {
      setPasswordSaving(false);
    }
  }

  return (
    <section className="page-container">
      <header className="settings-header">
        <div>
          <span className="eyebrow">SUPPLY CHAIN PLATFORM</span>
          <h1>Settings</h1>
          <p>
            Review the effective application configuration and manage your
            password.
          </p>
        </div>

        <button
          className="settings-refresh"
          type="button"
          onClick={() => setRefreshKey((key) => key + 1)}
          disabled={loading}
        >
          {loading ? "Refreshing..." : "Refresh settings"}
        </button>
      </header>

      {error && (
        <section className="settings-error" role="alert">
          <div>
            <strong>Unable to load settings</strong>
            <p>{error}</p>
          </div>
          <button
            className="settings-refresh"
            type="button"
            onClick={() => setRefreshKey((key) => key + 1)}
            disabled={loading}
          >
            Try again
          </button>
        </section>
      )}

      {loading && !settings && (
        <section className="settings-loading" aria-live="polite">
          <span className="settings-spinner" />
          <p>Loading settings...</p>
        </section>
      )}

      {settings && (
        <>
          <section className="settings-card">
            <div className="settings-card-header">
              <div>
                <h2>General</h2>
                <p>Effective application configuration</p>
              </div>
            </div>

            <dl className="settings-list">
              <div>
                <dt>Application name</dt>
                <dd>{settings.app_name}</dd>
              </div>
              <div>
                <dt>Environment</dt>
                <dd>{settings.app_env}</dd>
              </div>
              <div>
                <dt>Debug mode</dt>
                <dd>{settings.debug ? "Enabled" : "Disabled"}</dd>
              </div>
              <div>
                <dt>API prefix</dt>
                <dd>{settings.api_v1_prefix}</dd>
              </div>
              <div>
                <dt>Access token expiry</dt>
                <dd>{settings.access_token_expire_minutes} minutes</dd>
              </div>
              <div>
                <dt>JWT algorithm</dt>
                <dd>{settings.jwt_algorithm}</dd>
              </div>
              <div>
                <dt>Database</dt>
                <dd>{settings.mongo_db_name}</dd>
              </div>
            </dl>
          </section>

          <section className="settings-card">
            <div className="settings-card-header">
              <div>
                <h2>Administrator</h2>
                <p>Account details for this workspace</p>
              </div>
            </div>

            <dl className="settings-list">
              <div>
                <dt>Email</dt>
                <dd>{settings.admin.email}</dd>
              </div>
              <div>
                <dt>Full name</dt>
                <dd>{settings.admin.full_name}</dd>
              </div>
              <div>
                <dt>Tenant ID</dt>
                <dd>{settings.admin.tenant_id}</dd>
              </div>
            </dl>
          </section>

          <section className="settings-card">
            <div className="settings-card-header">
              <div>
                <h2>Change password</h2>
                <p>Update the password used for workspace sign-in</p>
              </div>
            </div>

            {passwordMessage && (
              <p className="settings-success" role="status">
                {passwordMessage}
              </p>
            )}

            {passwordError && (
              <p className="settings-error" role="alert">
                {passwordError}
              </p>
            )}

            <form className="settings-form" onSubmit={handleChangePassword}>
              <label htmlFor="settings-current-password">Current password</label>
              <input
                id="settings-current-password"
                type="password"
                autoComplete="current-password"
                value={currentPassword}
                onChange={(event) =>
                  setCurrentPassword(event.target.value)
                }
                required
              />

              <label htmlFor="settings-new-password">New password</label>
              <input
                id="settings-new-password"
                type="password"
                autoComplete="new-password"
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
                minLength={8}
                required
              />

              <button
                className="settings-submit"
                type="submit"
                disabled={passwordSaving}
              >
                {passwordSaving ? "Updating..." : "Update password"}
              </button>
            </form>
          </section>
        </>
      )}

      {!loading && !error && !settings && (
        <section className="settings-empty">
          Settings are not available yet.
        </section>
      )}
    </section>
  );
}
