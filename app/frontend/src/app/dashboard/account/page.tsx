"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { MfaCodeForm, MfaEnrolForm, RecoveryCodes, mfaErrorMessage } from "@/components/auth/Mfa";
import { apiFetch, confirmMfaSetup, startMfaSetup, type User } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { startKeycloakSignIn, useAuthConfig } from "@/lib/authConfig";
import { useI18n } from "@/lib/i18n";

export default function AccountPage() {
  const searchParams = useSearchParams();
  const initialTab = searchParams.get("tab") || "profile";
  const [tab, setTab] = useState(initialTab);
  
  return (
    <div className="container-fluid py-4">
      <h3 className="fw-bold mb-4 text-dark">Account Settings</h3>
      
      <div className="row">
        <div className="col-md-3 mb-4">
          <div className="card shadow-sm border-0">
            <div className="list-group list-group-flush rounded-3">
              <button
                className={`list-group-item list-group-item-action d-flex align-items-center gap-3 py-3 ${tab === "profile" ? "active bg-primary text-white border-primary" : "border-0"}`}
                onClick={() => setTab("profile")}
              >
                <i className="bi bi-person fs-5" />
                <span className="fw-medium">My Profile</span>
              </button>
              <button
                className={`list-group-item list-group-item-action d-flex align-items-center gap-3 py-3 ${tab === "security" ? "active bg-primary text-white border-primary" : "border-0"}`}
                onClick={() => setTab("security")}
              >
                <i className="bi bi-shield-lock fs-5" />
                <span className="fw-medium">Security</span>
              </button>
              <button
                className={`list-group-item list-group-item-action d-flex align-items-center gap-3 py-3 ${tab === "activity" ? "active bg-primary text-white border-primary" : "border-0"}`}
                onClick={() => setTab("activity")}
              >
                <i className="bi bi-clock-history fs-5" />
                <span className="fw-medium">Activity Log</span>
              </button>
            </div>
          </div>
        </div>
        
        <div className="col-md-9">
          {tab === "profile" && <ProfileTab />}
          {tab === "security" && <SecurityTab />}
          {tab === "activity" && <ActivityTab />}
        </div>
      </div>
    </div>
  );
}

function ProfileTab() {
  const { user, setUser } = useAuth();
  const [fullName, setFullName] = useState("");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  
  useEffect(() => {
    if (user) {
      setFullName(user.full_name || "");
    }
  }, [user]);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setMessage("");
    try {
      const updated = await apiFetch<User>("/api/auth/me/", {
        method: "PUT",
        body: JSON.stringify({ ...user, full_name: fullName }),
      });
      setUser(updated);
      setMessage("Profile updated successfully.");
    } catch (err: any) {
      setMessage("Failed to update profile.");
    } finally {
      setSaving(false);
    }
  }

  if (!user) return null;

  return (
    <div className="card shadow-sm border-0">
      <div className="card-body p-4">
        <h5 className="fw-bold mb-4">Profile Information</h5>
        {message && (
          <div className={`alert ${message.includes("success") ? "alert-success" : "alert-danger"} py-2 small`}>
            {message}
          </div>
        )}
        <form onSubmit={handleSave}>
          <div className="mb-3">
            <label className="form-label text-muted small fw-bold">Email Address</label>
            <input type="email" className="form-control bg-light" value={user.email} disabled />
            <div className="form-text">Your email address cannot be changed.</div>
          </div>
          <div className="mb-4">
            <label className="form-label text-muted small fw-bold">Full Name</label>
            <input 
              type="text" 
              className="form-control" 
              value={fullName} 
              onChange={e => setFullName(e.target.value)} 
              placeholder="Enter your full name" 
            />
          </div>
          
          <div className="mb-4">
            <label className="form-label text-muted small fw-bold">Assigned Roles</label>
            <div className="d-flex flex-wrap gap-2">
              {user.role_codes.map(r => (
                <span key={r} className="badge bg-secondary">{r.replace("_", " ")}</span>
              ))}
              {user.role_codes.length === 0 && <span className="text-muted small">No roles assigned.</span>}
            </div>
          </div>
          
          <button type="submit" className="btn btn-primary px-4" disabled={saving}>
            {saving ? "Saving..." : "Save Changes"}
          </button>
        </form>
      </div>
    </div>
  );
}

function SecurityTab() {
  const { config } = useAuthConfig();
  if (!config) return null;
  return config.local_login_enabled ? <LocalSecurity /> : <KeycloakSecurity accountUrl={config.account_url} />;
}

/** Keycloak owns the password and devices; SPIMIS only records whether to ask for 2FA. */
function KeycloakSecurity({ accountUrl }: { accountUrl: string | null }) {
  const { user, setUser } = useAuth();
  const { t } = useI18n();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (!user) return null;

  async function turnOff() {
    if (!window.confirm(`${t("mfa.turnOff")}?`)) return;
    setBusy(true);
    setError("");
    try {
      const data = await apiFetch<{ user: User }>("/api/auth/mfa/disable/", { method: "POST" });
      setUser(data.user);
    } catch (err) {
      setError(mfaErrorMessage(err, t));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card shadow-sm border-0">
      <div className="card-body p-4">
        <h5 className="fw-bold mb-3">{t("mfa.codeTitle")}</h5>
        <p className="mb-3">
          <span className={`badge me-2 ${user.mfa_enabled ? "bg-success" : "bg-secondary"}`}>
            {user.mfa_enabled ? "ON" : "OFF"}
          </span>
          {user.mfa_enabled ? t("mfa.statusOn") : t("mfa.statusOff")}
          {user.mfa_required && <span className="text-muted small ms-2">{t("mfa.mandatory")}</span>}
        </p>
        {error && <div className="alert alert-danger py-2 small">{error}</div>}
        {!user.mfa_enabled && (
          <button
            className="btn btn-primary"
            onClick={() => startKeycloakSignIn({ next: "/dashboard/account?tab=security", mfa: true })}
          >
            {t("mfa.turnOn")}
          </button>
        )}
        {user.mfa_enabled && !user.mfa_required && (
          <button className="btn btn-outline-danger" disabled={busy} onClick={turnOff}>
            {t("mfa.turnOff")}
          </button>
        )}
        <hr className="my-4" />
        <p className="mb-3">{t("account.keycloak")}</p>
        {accountUrl && (
          <a className="btn btn-outline-secondary" href={accountUrl} target="_blank" rel="noopener noreferrer">
            {t("account.keycloakOpen")}
          </a>
        )}
      </div>
    </div>
  );
}

function LocalSecurity() {
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState({ type: "", text: "" });

  async function handlePasswordChange(e: React.FormEvent) {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      setMessage({ type: "danger", text: "New passwords do not match." });
      return;
    }
    
    setSaving(true);
    setMessage({ type: "", text: "" });
    
    try {
      await apiFetch("/api/auth/password/change/", {
        method: "POST",
        body: JSON.stringify({
          old_password: oldPassword,
          new_password: newPassword
        }),
      });
      setMessage({ type: "success", text: "Password changed successfully." });
      setOldPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err: any) {
      if (err.data && err.data.old_password) {
         setMessage({ type: "danger", text: "Incorrect current password." });
      } else if (err.data && err.data.new_password) {
         setMessage({ type: "danger", text: err.data.new_password.join(" ") });
      } else {
         setMessage({ type: "danger", text: "Failed to change password." });
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
    <div className="card shadow-sm border-0">
      <div className="card-body p-4">
        <h5 className="fw-bold mb-4">Change Password</h5>
        
        {message.text && (
          <div className={`alert alert-${message.type} py-2 small`}>
            {message.text}
          </div>
        )}
        
        <form onSubmit={handlePasswordChange}>
          <div className="mb-3">
            <label className="form-label text-muted small fw-bold">Current Password</label>
            <input 
              type="password" 
              className="form-control" 
              required
              value={oldPassword}
              onChange={e => setOldPassword(e.target.value)}
            />
          </div>
          <div className="mb-3">
            <label className="form-label text-muted small fw-bold">New Password</label>
            <input 
              type="password" 
              className="form-control" 
              required
              minLength={8}
              value={newPassword}
              onChange={e => setNewPassword(e.target.value)}
            />
          </div>
          <div className="mb-4">
            <label className="form-label text-muted small fw-bold">Confirm New Password</label>
            <input 
              type="password" 
              className="form-control" 
              required
              minLength={8}
              value={confirmPassword}
              onChange={e => setConfirmPassword(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary px-4" disabled={saving}>
            {saving ? "Updating..." : "Update Password"}
          </button>
        </form>
      </div>
    </div>
    <TwoFactorCard />
    </>
  );
}

function ActivityTab() {
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<{ results: any[] }>("/api/audit-logs/?limit=50")
      .then(res => setLogs(res.results || []))
      .catch(() => setLogs([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="card shadow-sm border-0">
      <div className="card-body p-4">
        <h5 className="fw-bold mb-4">Activity Log</h5>
        <p className="text-muted small mb-4">A record of your recent actions and logins in the system.</p>
        
        {loading ? (
          <div className="text-center py-4 text-muted">
            <div className="spinner-border spinner-border-sm me-2" />
            Loading logs...
          </div>
        ) : logs.length === 0 ? (
          <div className="text-center py-4 text-muted">No recent activity found.</div>
        ) : (
          <div className="table-responsive">
            <table className="table table-hover align-middle">
              <thead className="table-light text-muted small">
                <tr>
                  <th>Time</th>
                  <th>Action</th>
                  <th>Entity</th>
                  <th>IP Address</th>
                </tr>
              </thead>
              <tbody className="small">
                {logs.map(log => (
                  <tr key={log.id}>
                    <td className="text-muted">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td>
                      <span className={`badge ${log.action.includes("login") ? "bg-info" : log.action === "update" ? "bg-warning text-dark" : "bg-primary"}`}>
                        {log.action.toUpperCase()}
                      </span>
                    </td>
                    <td className="fw-medium">
                      {log.entity} {log.entity_id ? `#${log.entity_id}` : ""}
                    </td>
                    <td className="text-muted font-monospace">{log.ip_address || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

/** Two-factor authentication: status, enrol, turn off, new recovery codes. */
function TwoFactorCard() {
  const { user, setUser } = useAuth();
  const { t } = useI18n();
  const [mode, setMode] = useState<"idle" | "enrol" | "disable" | "regenerate" | "codes">("idle");
  const [enrol, setEnrol] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [codes, setCodes] = useState<string[]>([]);
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (!user) return null;

  async function run(action: () => Promise<void>) {
    setError("");
    setBusy(true);
    try {
      await action();
    } catch (err) {
      setError(mfaErrorMessage(err, t));
    } finally {
      setBusy(false);
    }
  }

  const reset = () => {
    setMode("idle");
    setEnrol(null);
    setPassword("");
    setError("");
  };

  return (
    <div className="card shadow-sm border-0 mt-4">
      <div className="card-body p-4">
        <h5 className="fw-bold mb-3">
          <i className="bi bi-shield-lock me-2" />
          {t("mfa.codeTitle")}
        </h5>

        {mode === "idle" && (
          <>
            <p className="mb-3">
              <span className={`badge me-2 ${user.mfa_enabled ? "bg-success" : "bg-secondary"}`}>
                {user.mfa_enabled ? "ON" : "OFF"}
              </span>
              {user.mfa_enabled ? t("mfa.statusOn") : t("mfa.statusOff")}
              {user.mfa_required && <span className="text-muted small ms-2">{t("mfa.mandatory")}</span>}
            </p>
            {!user.mfa_enabled && (
              <button
                className="btn btn-primary"
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    setEnrol(await startMfaSetup());
                    setMode("enrol");
                  })
                }
              >
                {t("mfa.turnOn")}
              </button>
            )}
            {user.mfa_enabled && (
              <div className="d-flex gap-2 flex-wrap">
                <button className="btn btn-outline-primary" onClick={() => setMode("regenerate")}>
                  {t("mfa.newCodes")}
                </button>
                {!user.mfa_required && (
                  <button className="btn btn-outline-danger" onClick={() => setMode("disable")}>
                    {t("mfa.turnOff")}
                  </button>
                )}
              </div>
            )}
          </>
        )}

        {mode === "enrol" && enrol && (
          <div style={{ maxWidth: 420 }}>
            <MfaEnrolForm
              secret={enrol.secret}
              otpauthUri={enrol.otpauth_uri}
              busy={busy}
              error={error}
              onConfirm={(code) =>
                run(async () => {
                  const result = await confirmMfaSetup(code);
                  if (result.kind === "signed_in") {
                    setUser(result.user);
                    setCodes(result.recovery_codes ?? []);
                    setMode("codes");
                  }
                })
              }
            />
          </div>
        )}

        {mode === "regenerate" && (
          <div style={{ maxWidth: 420 }}>
            <p className="small text-muted">{t("mfa.codeHelp")}</p>
            <MfaCodeForm
              busy={busy}
              error={error}
              allowRecovery={false}
              submitLabel={t("mfa.newCodes")}
              onSubmit={(code) =>
                run(async () => {
                  const data = await apiFetch<{ recovery_codes: string[] }>(
                    "/api/auth/mfa/recovery-codes/",
                    { method: "POST", body: JSON.stringify({ code }) },
                  );
                  setCodes(data.recovery_codes);
                  setMode("codes");
                })
              }
            />
          </div>
        )}

        {mode === "disable" && (
          <div style={{ maxWidth: 420 }}>
            <div className="mb-3">
              <label className="form-label text-muted small fw-bold">{t("mfa.password")}</label>
              <input
                type="password"
                className="form-control"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <p className="small text-muted">{t("mfa.codeHelp")}</p>
            <MfaCodeForm
              busy={busy}
              error={error}
              submitLabel={t("mfa.turnOff")}
              onSubmit={(code) =>
                run(async () => {
                  const data = await apiFetch<{ user: User }>("/api/auth/mfa/disable/", {
                    method: "POST",
                    body: JSON.stringify({ password, code }),
                  });
                  setUser(data.user);
                  reset();
                })
              }
            />
          </div>
        )}

        {mode === "codes" && (
          <div style={{ maxWidth: 420 }}>
            <RecoveryCodes codes={codes} onDone={reset} />
          </div>
        )}

        {mode !== "idle" && mode !== "codes" && (
          <button className="btn btn-link px-0 mt-2" onClick={reset}>
            {t("common.cancel")}
          </button>
        )}
      </div>
    </div>
  );
}
