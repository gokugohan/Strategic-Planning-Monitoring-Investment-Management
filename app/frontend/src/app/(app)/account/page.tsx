"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { AuditTable, type AuditEntry } from "@/components/AuditTable";
import { MfaCodeForm, MfaEnrolForm, RecoveryCodes, mfaErrorMessage } from "@/components/auth/Mfa";
import { PasswordForm } from "@/components/auth/PasswordForm";
import { apiFetch, confirmMfaSetup, startMfaSetup, type Paginated, type User } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

const TABS = ["profile", "security", "activity"] as const;

export default function AccountPage() {
  const { t } = useI18n();
  const router = useRouter();
  const wanted = useSearchParams().get("tab");
  const tab = TABS.find((name) => name === wanted) ?? "profile";

  return (
    <div>
      <h1 className="h3 mb-3">{t("account.title")}</h1>
      <ul className="nav nav-pills gap-1 mb-4">
        {TABS.map((name) => (
          <li key={name} className="nav-item">
            <button
              type="button"
              className={`nav-link ${tab === name ? "active" : ""}`}
              aria-current={tab === name ? "page" : undefined}
              onClick={() => router.replace(`/account?tab=${name}`)}
            >
              {t(`account.${name}`)}
            </button>
          </li>
        ))}
      </ul>
      {tab === "profile" && <ProfileTab />}
      {tab === "security" && <SecurityTab />}
      {tab === "activity" && <ActivityTab />}
    </div>
  );
}

function ProfileTab() {
  const { t } = useI18n();
  const { user, setUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState<"" | "saved" | "failed">("");
  if (!user) return null;

  async function save(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setResult("");
    try {
      setUser(
        await apiFetch<User>("/api/auth/me/", {
          method: "PATCH",
          body: JSON.stringify({ full_name: fullName }),
        }),
      );
      setResult("saved");
    } catch {
      setResult("failed");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="card" style={{ maxWidth: 640 }}>
      <form className="card-body" onSubmit={save}>
        <div className="mb-3">
          <label className="form-label" htmlFor="account-email">
            {t("account.email")}
          </label>
          <input id="account-email" type="email" className="form-control" value={user.email} disabled />
          <div className="form-text">{t("account.emailFixed")}</div>
        </div>
        <div className="mb-3">
          <label className="form-label" htmlFor="account-name">
            {t("account.fullName")}
          </label>
          <input
            id="account-name"
            className="form-control"
            maxLength={255}
            autoComplete="name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
          />
        </div>
        <dl className="mb-3">
          <dt className="fw-normal">{t("c.roles")}</dt>
          <dd className="mb-2">
            {user.role_codes.map((r) => t(`role.${r}`)).join(", ") || t("account.noRoles")}
          </dd>
          <dt className="fw-normal">{t("c.ministry")}</dt>
          <dd className="mb-0">{user.ministry_name ?? "—"}</dd>
        </dl>
        {result && (
          <div
            className={`alert py-2 small ${result === "saved" ? "alert-success" : "alert-danger"}`}
            role="status"
          >
            {t(result === "saved" ? "c.saved" : "c.saveFailed")}
          </div>
        )}
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? t("c.saving") : t("c.save")}
        </button>
      </form>
    </div>
  );
}

function SecurityTab() {
  const { t } = useI18n();
  const [changed, setChanged] = useState(false);
  return (
    <div style={{ maxWidth: 640 }}>
      <div className="card">
        <div className="card-body">
          <h2 className="h5 mb-3">{t("account.changePassword")}</h2>
          {changed && (
            <div className="alert alert-success py-2 small" role="status">
              {t("account.passwordChanged")}
            </div>
          )}
          <PasswordForm onChanged={() => setChanged(true)} />
        </div>
      </div>
      <TwoFactorCard />
    </div>
  );
}

function ActivityTab() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [entries, setEntries] = useState<AuditEntry[] | null>(null);
  const [failed, setFailed] = useState(false);
  const userId = user?.id;

  useEffect(() => {
    apiFetch<Paginated<AuditEntry>>(`/api/audit-logs/?page_size=50&actor=${userId}`)
      .then((res) => setEntries(res.results))
      .catch(() => setFailed(true));
  }, [userId]);

  return (
    <div className="card">
      <div className="card-body">
        <p className="text-secondary">{t("account.activityHelp")}</p>
        {failed && <div className="alert alert-danger py-2 small" role="alert">{t("c.loadFailed")}</div>}
        {!entries && !failed && <p className="text-secondary mb-0">{t("c.loading")}</p>}
        {entries?.length === 0 && <p className="text-secondary mb-0">{t("account.noActivity")}</p>}
        {!!entries?.length && <AuditTable entries={entries} own />}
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
    <div className="card mt-4">
      <div className="card-body p-4">
        <h2 className="h5 mb-3">
          {t("mfa.codeTitle")}
        </h2>

        {mode === "idle" && (
          <>
            <p className="mb-3">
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
              <label className="form-label" htmlFor="mfa-off-password">{t("mfa.password")}</label>
              <input
                id="mfa-off-password"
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
            {t("c.cancel")}
          </button>
        )}
      </div>
    </div>
  );
}
