"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

export default function LoginPage() {
  const { signIn } = useAuth();
  const { t } = useI18n();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await signIn(email, password);
      router.replace("/dashboard");
    } catch {
      setError(t("login.error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main
      className="min-vh-100 d-flex align-items-center justify-content-center p-3"
      style={{ background: "var(--spimis-body-bg)" }}
    >
      <div style={{ maxWidth: 400, width: "100%" }}>
        <div className="text-center mb-3">
          <span
            className="d-inline-flex align-items-center justify-content-center rounded-3 mb-2"
            style={{ width: 56, height: 56, background: "var(--spimis-accent)" }}
          >
            <i className="bi bi-buildings fs-3 text-white" />
          </span>
          <h1 className="h4 fw-bold mb-0">{t("app.name")}</h1>
          <p className="text-secondary small mb-0">{t("app.tagline")}</p>
        </div>

        <form onSubmit={onSubmit} className="card shadow-sm border-0">
          <div className="card-body p-4">
            <p className="text-secondary mb-3">{t("login.title")}</p>

            <div className="input-group mb-3">
              <span className="input-group-text bg-white">
                <i className="bi bi-envelope" />
              </span>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="form-control"
                placeholder={t("login.email")}
                aria-label={t("login.email")}
              />
            </div>

            <div className="input-group mb-3">
              <span className="input-group-text bg-white">
                <i className="bi bi-lock" />
              </span>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="form-control"
                placeholder={t("login.password")}
                aria-label={t("login.password")}
              />
            </div>

            {error && <div className="alert alert-danger py-2 small">{error}</div>}

            <button type="submit" disabled={busy} className="btn btn-primary w-100">
              {busy ? t("common.loading") : t("login.submit")}
            </button>
          </div>
        </form>
      </div>
    </main>
  );
}
