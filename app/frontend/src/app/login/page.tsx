"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import {
  ErrorAlert,
  MfaCodeForm,
  MfaEnrolForm,
  RecoveryCodes,
  mfaErrorMessage,
} from "@/components/auth/Mfa";
import { PublicShell, useOfficialNames } from "@/components/public/PublicShell";
import { ApiError, startMfaSetup, type LoginResult } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useSettings } from "@/lib/settings";

import styles from "./login.module.css";

export default function LoginPage() {
  const { signIn, verifyMfa, completeMfaSetup } = useAuth();
  const { t } = useI18n();
  const { settings } = useSettings();
  const { system } = useOfficialNames();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // Login steps: password -> (2FA code | 2FA enrolment -> recovery codes) -> dashboard
  const [step, setStep] = useState<"password" | "code" | "setup" | "codes">("password");
  const [mfaToken, setMfaToken] = useState("");
  const [enrol, setEnrol] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [recoveryCodes, setRecoveryCodes] = useState<string[]>([]);
  const [showPassword, setShowPassword] = useState(false);
  const [capsLock, setCapsLock] = useState(false);

  function restart(message = "") {
    setStep("password");
    setMfaToken("");
    setEnrol(null);
    setPassword("");
    setError(message);
  }

  async function handle(result: LoginResult) {
    if (result.kind === "mfa_required") {
      setMfaToken(result.mfa_token);
      setStep("code");
    } else if (result.kind === "mfa_setup_required") {
      setMfaToken(result.mfa_token);
      setEnrol(await startMfaSetup(result.mfa_token));
      setStep("setup");
    } else if (result.recovery_codes?.length) {
      setRecoveryCodes(result.recovery_codes);
      setStep("codes");
    } else {
      if (result.recovery_codes_remaining !== undefined && result.recovery_codes_remaining <= 3) {
        window.alert(t("mfa.lowCodes"));
      }
      router.replace("/overview");
    }
  }

  async function run(action: () => Promise<void>, onError: (err: unknown) => string) {
    setError("");
    setBusy(true);
    try {
      await action();
    } catch (err) {
      const message = onError(err);
      if (err instanceof ApiError && err.status === 401 && step !== "password") restart(message);
      else setError(message);
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    run(
      async () => handle(await signIn(email, password)),
      (err) =>
        err instanceof ApiError && err.status === 429
          ? ((err.data as { detail?: string })?.detail ?? t("login.locked"))
          : t("login.error"),
    );
  }

  const stepTitle =
    step === "code" ? t("mfa.codeTitle") : step === "setup" ? t("mfa.setupTitle") : null;

  return (
    <PublicShell>
      <div className={styles.band}>
        <div className={`container-xl ${styles.columns}`}>
          <div className={styles.intro}>
            <h1 className="fw-bold mb-2">{system}</h1>
            {settings.portal_tagline && settings.portal_tagline !== settings.portal_name && <p className="mb-0">{settings.portal_tagline}</p>}
          </div>
          <div className={styles.card}>
            {settings.maintenance_mode && (
              <div className="alert alert-warning small d-flex gap-2" role="status">
                <i className="bi bi-tools" aria-hidden="true" />
                {t("login.maintenance")}
              </div>
            )}

            {stepTitle ? (
              <div className="mb-4">
                <h2 className="h4 fw-bold mb-1">
                  <i className="bi bi-shield-lock me-2" aria-hidden="true" />
                  {stepTitle}
                </h2>
                <p className="small text-body-secondary mb-0">
                  {step === "code" ? t("mfa.codeHelp") : t("mfa.setupRequired")}
                </p>
              </div>
            ) : (
              step === "password" && (
                <div className="mb-4">
                  <h2 className="h4 fw-bold mb-1">{t("login.heading")}</h2>
                  <p className="text-body-secondary mb-0">{t("login.subheading")}</p>
                </div>
              )
            )}

            {step === "code" && (
              <MfaCodeForm
                busy={busy}
                error={error}
                onSubmit={(code) =>
                  run(async () => handle(await verifyMfa(mfaToken, code)), (err) => mfaErrorMessage(err, t))
                }
              />
            )}

            {step === "setup" && enrol && (
              <MfaEnrolForm
                secret={enrol.secret}
                otpauthUri={enrol.otpauth_uri}
                busy={busy}
                error={error}
                onConfirm={(code) =>
                  run(
                    async () => handle(await completeMfaSetup(mfaToken, code)),
                    (err) => mfaErrorMessage(err, t),
                  )
                }
              />
            )}

            {step === "codes" && (
              <RecoveryCodes codes={recoveryCodes} onDone={() => router.replace("/overview")} />
            )}

            {(step === "code" || step === "setup") && (
              <button type="button" className="btn btn-link w-100 small text-decoration-none" onClick={() => restart()}>
                <i className="bi bi-arrow-left me-1" aria-hidden="true" />
                {t("mfa.back")}
              </button>
            )}

            {step === "password" && (
              <form onSubmit={onSubmit}>
                <div className="mb-3">
                  <label htmlFor="emailInput" className="form-label fw-medium">
                    {t("login.email")}
                  </label>
                  <input
                    type="email"
                    required
                    autoComplete="username"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="form-control"
                    id="emailInput"
                    inputMode="email"
                    spellCheck={false}
                  />
                </div>

                <div className="mb-3">
                  <label htmlFor="passwordInput" className="form-label fw-medium">
                    {t("login.password")}
                  </label>
                  <div className="input-group">
                    <input
                      type={showPassword ? "text" : "password"}
                      required
                      autoComplete="current-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      onKeyUp={(e) => setCapsLock(e.getModifierState("CapsLock"))}
                      onKeyDown={(e) => setCapsLock(e.getModifierState("CapsLock"))}
                      onBlur={() => setCapsLock(false)}
                      className="form-control"
                      id="passwordInput"
                      aria-describedby={capsLock ? "capsLockNote" : undefined}
                    />
                    <button
                      type="button"
                      className="btn btn-outline-secondary"
                      onClick={() => setShowPassword((v) => !v)}
                      aria-label={showPassword ? t("login.hidePassword") : t("login.showPassword")}
                      aria-pressed={showPassword}
                    >
                      <i className={`bi ${showPassword ? "bi-eye-slash" : "bi-eye"} me-1`} aria-hidden="true" />
                      {showPassword ? t("login.hide") : t("login.show")}
                    </button>
                  </div>
                  {capsLock && (
                    <div id="capsLockNote" className="form-text text-warning-emphasis" role="status">
                      <i className="bi bi-capslock-fill me-1" aria-hidden="true" />
                      {t("login.capsLock")}
                    </div>
                  )}
                </div>

                <ErrorAlert message={error} />

                <button type="submit" disabled={busy} className={`btn w-100 py-2 fw-semibold ${styles.submit}`}>
                  {busy && <span className="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true" />}
                  {busy ? t("common.loading") : t("login.submit")}
                </button>

                <p className="small text-body-secondary mt-3 mb-0">
                    {t("login.forgot")}{" "}
                    {settings.support_email ? (
                      <a href={`mailto:${settings.support_email}`}>{t("login.forgotHelp")}</a>
                    ) : (
                      t("login.forgotHelp")
                    )}
                    .
                </p>
              </form>
            )}

            <p className="small text-body-secondary border-top pt-3 mt-3 mb-0">
              <i className="bi bi-lock me-1" aria-hidden="true" />
              {t("login.warning")}
            </p>
          </div>
        </div>
      </div>
    </PublicShell>
  );
}
