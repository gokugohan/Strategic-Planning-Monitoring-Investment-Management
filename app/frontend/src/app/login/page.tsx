"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  ErrorAlert,
  MfaCodeForm,
  MfaEnrolForm,
  RecoveryCodes,
  mfaErrorMessage,
} from "@/components/auth/Mfa";
import { ApiError, startMfaSetup, type LoginResult } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { startKeycloakSignIn, useAuthConfig } from "@/lib/authConfig";
import { LOCALES, useI18n, type Locale } from "@/lib/i18n";
import { useSettings } from "@/lib/settings";

import styles from "./login.module.css";

export default function LoginPage() {
  const { signIn, verifyMfa, completeMfaSetup } = useAuth();
  const { t, locale, setLocale } = useI18n();
  const { settings } = useSettings();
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
  const { config, failed } = useAuthConfig();
  const [ssoError, setSsoError] = useState("");
  const keycloak = config?.oidc_enabled ?? false;
  const localForm = config?.local_login_enabled ?? false;

  // The API sends people back here with a reason when a Keycloak sign-in fails.
  useEffect(() => {
    const code = new URLSearchParams(window.location.search).get("auth_error");
    if (!code) return;
    setSsoError(code);
    window.history.replaceState(null, "", "/login");
  }, []);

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
      router.replace("/dashboard");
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
  const logo = settings.logo || "/logo.png";

  return (
    <div className={styles.page}>
      <div className={styles.banner}>
        <div className="container-fluid px-3 px-lg-4 py-1 d-flex flex-wrap align-items-center gap-2">
          <i className="bi bi-bank2" aria-hidden="true" />
          <span>
            <span className="fw-semibold text-white">{t("login.country")}</span>
          </span>
          <label className="visually-hidden" htmlFor="login-language">
            {t("login.language")}
          </label>
          <select
            id="login-language"
            className="form-select form-select-sm w-auto ms-auto py-0"
            value={locale}
            onChange={(e) => setLocale(e.target.value as Locale)}
          >
            {LOCALES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className={`${styles.body} row g-0`}>
        {/* Who runs the system and what it is for */}
        <section className={`${styles.identity} col-lg-5 d-none d-lg-flex`} aria-label={settings.institution}>
          <div>
            <div className="d-flex align-items-center gap-3 mb-4">
              <div className={styles.emblem}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={logo} alt="" />
              </div>
              <div className={styles.institution}>{settings.institution}</div>
            </div>
            <h1 className="h2 fw-bold mb-2">{settings.portal_name}</h1>
            {settings.portal_tagline && settings.portal_tagline !== settings.portal_name && (
              <p className={`${styles.muted} mb-0`}>{settings.portal_tagline}</p>
            )}
            <Link href="/public" className={`${styles.publicLink} mt-4`}>
              <i className="bi bi-bar-chart-line me-2" aria-hidden="true" />
              {t("login.public")}
              <i className="bi bi-arrow-right ms-2" aria-hidden="true" />
            </Link>
          </div>
        </section>

        <main className={`${styles.formSide} col-12 col-lg-7`}>
          <div className={styles.form}>
            {/* On small screens the identity panel is hidden: show who this is. */}
            <div className="d-lg-none text-center mb-4">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={logo} alt="" width={72} height={72} className="rounded-circle mb-2" style={{ objectFit: "contain" }} />
              <div className="small fw-semibold text-body-secondary">{settings.institution}</div>
              <div className="fw-bold">{settings.portal_name}</div>
            </div>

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
                  <h2 className="h3 fw-bold mb-1">{t("login.heading")}</h2>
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
              <RecoveryCodes codes={recoveryCodes} onDone={() => router.replace("/dashboard")} />
            )}

            {(step === "code" || step === "setup") && (
              <button type="button" className="btn btn-link w-100 small text-decoration-none" onClick={() => restart()}>
                <i className="bi bi-arrow-left me-1" aria-hidden="true" />
                {t("mfa.back")}
              </button>
            )}

            {step === "password" && !config && !failed && (
              <div className="text-center py-4">
                <span className="spinner-border spinner-border-sm" role="status" aria-label={t("common.loading")} />
              </div>
            )}
            {step === "password" && failed && <ErrorAlert message={t("login.sso.unavailable")} />}

            {step === "password" && keycloak && (
              <>
                <ErrorAlert
                  message={
                    ssoError &&
                    (["no_account", "disabled", "mfa", "cancelled", "unavailable"].includes(ssoError)
                      ? t(`login.sso.${ssoError}`)
                      : t("login.sso.expired"))
                  }
                />
                <button
                  type="button"
                  disabled={busy}
                  className={`btn btn-lg w-100 fw-semibold ${styles.submit}`}
                  onClick={() => {
                    setBusy(true);
                    startKeycloakSignIn({ locale });
                  }}
                >
                  {t("login.submit")}
                </button>
                <p className="small text-body-secondary mt-3 mb-0">{t("login.sso.help")}</p>
                {localForm && <hr className="my-4" />}
              </>
            )}

            {step === "password" && localForm && (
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
                    className="form-control form-control-lg"
                    id="emailInput"
                    inputMode="email"
                    spellCheck={false}
                  />
                </div>

                <div className="mb-3">
                  <label htmlFor="passwordInput" className="form-label fw-medium">
                    {t("login.password")}
                  </label>
                  <div className="input-group input-group-lg">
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
                      className="btn btn-outline-secondary fs-6"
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

                <button type="submit" disabled={busy} className={`btn btn-lg w-100 fw-semibold ${styles.submit}`}>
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

            <p className="small text-body-secondary mt-4 mb-0">
              <i className="bi bi-lock me-1" aria-hidden="true" />
              {t("login.warning")}
            </p>

            <Link href="/public" className="d-lg-none d-block text-center small mt-4">
              <i className="bi bi-bar-chart-line me-1" aria-hidden="true" />
              {t("login.public")}
            </Link>
          </div>
        </main>
      </div>

      <footer className={styles.footer}>
        <div className="container-fluid px-3 px-lg-4 py-2 d-flex flex-wrap gap-2 justify-content-between">
          <span>
            © {new Date().getFullYear()} {settings.institution}. {t("login.rights")}
          </span>
          <span>
            {settings.portal_short_name}
            {settings.support_email && (
              <>
                {" · "}
                <a href={`mailto:${settings.support_email}`}>{settings.support_email}</a>
              </>
            )}
          </span>
        </div>
      </footer>
    </div>
  );
}
