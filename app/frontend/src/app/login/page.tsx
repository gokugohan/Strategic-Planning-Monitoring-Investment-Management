"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import Image from "next/image";

import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useSettings } from "@/lib/settings";

export default function LoginPage() {
  const { signIn } = useAuth();
  const { t } = useI18n();
  const { settings } = useSettings();
  const router = useRouter();
  const [email, setEmail] = useState("admin@spimis.gov.tl");
  const [password, setPassword] = useState("password");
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
    <main className="container-fluid min-vh-100 p-0" style={{ backgroundColor: "#f8fafc" }}>
      <div className="row g-0 min-vh-100">
        {/* Left Side: Brand and Image */}
        <div 
          className="col-12 col-lg-6 d-none d-lg-flex align-items-center justify-content-center position-relative overflow-hidden"
          style={{ backgroundColor: "#0f172a" }}
        >
          <Image 
            src="/login-bg.png" 
            alt="SPIMIS Background" 
            fill 
            className="object-fit-cover opacity-75"
            priority
          />
          {/* Elegant dark gradient overlay for text legibility */}
          <div className="position-absolute top-0 start-0 w-100 h-100" style={{ background: "linear-gradient(to bottom, rgba(15, 23, 42, 0.3), rgba(15, 23, 42, 0.9))" }} />
          
          <div className="position-relative z-1 text-center px-5">
            {settings.logo || true ? (
              <div 
                className="d-inline-flex align-items-center justify-content-center rounded-4 mb-4 shadow-sm border border-white border-opacity-10 overflow-hidden"
                style={{ width: 120, height: 120, background: "rgba(255, 255, 255, 0.9)", backdropFilter: "blur(12px)" }}
              >
                <img src={settings.logo || "/logo.png"} alt="Logo" style={{ width: "100%", height: "100%", objectFit: "contain", padding: "10px" }} />
              </div>
            ) : null}
            <h1 className="display-5 fw-bold mb-3" style={{ color: "#f8fafc", letterSpacing: "-0.02em" }}>
              {settings.portal_name}
            </h1>
            <p className="fs-5 mx-auto mb-2" style={{ maxWidth: "450px", color: "#94a3b8", fontWeight: 400 }}>
              {settings.portal_tagline}
            </p>
            <p className="fs-6 mx-auto fw-medium" style={{ color: "#cbd5e1" }}>
              {settings.institution}
            </p>
          </div>
        </div>

        {/* Right Side: Login Form */}
        <div className="col-12 col-lg-6 d-flex align-items-center justify-content-center p-4 p-sm-5 bg-white">
          <div style={{ maxWidth: "420px", width: "100%" }}>
            
            {/* Mobile Header */}
            <div className="d-lg-none text-center mb-5">
              {settings.logo || true ? (
                <div 
                  className="d-inline-flex align-items-center justify-content-center rounded-4 mb-3 shadow-sm border overflow-hidden"
                  style={{ width: 80, height: 80, background: "#fff" }}
                >
                  <img src={settings.logo || "/logo.png"} alt="Logo" style={{ width: "100%", height: "100%", objectFit: "contain", padding: "8px" }} />
                </div>
              ) : null}
              <h2 className="h3 fw-bold mb-1" style={{ color: "#1e293b", letterSpacing: "-0.02em" }}>
                {settings.portal_name}
              </h2>
              <p className="mb-1" style={{ color: "#64748b" }}>{settings.portal_tagline}</p>
              <p className="small fw-semibold" style={{ color: "#475569" }}>{settings.institution}</p>
            </div>

            {/* Desktop Header */}
            <div className="mb-5 d-none d-lg-block">
              <h2 className="fw-bolder mb-2" style={{ color: "#0f172a", fontSize: "2rem", letterSpacing: "-0.02em" }}>
                Welcome back
              </h2>
              <p className="fs-6" style={{ color: "#64748b" }}>{t("login.title")}</p>
            </div>
            
            {/* Mobile Title */}
            <div className="mb-4 d-lg-none text-center">
              <p className="fs-6" style={{ color: "#64748b" }}>{t("login.title")}</p>
            </div>

            <form onSubmit={onSubmit}>
              <div className="form-floating mb-3">
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="form-control"
                  id="emailInput"
                  placeholder={t("login.email")}
                  style={{ borderColor: "#cbd5e1", color: "#334155", borderRadius: "0.5rem" }}
                />
                <label htmlFor="emailInput" style={{ color: "#64748b" }}>{t("login.email")}</label>
              </div>

              <div className="form-floating mb-4">
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="form-control"
                  id="passwordInput"
                  placeholder={t("login.password")}
                  style={{ borderColor: "#cbd5e1", color: "#334155", borderRadius: "0.5rem" }}
                />
                <label htmlFor="passwordInput" style={{ color: "#64748b" }}>{t("login.password")}</label>
              </div>

              {error && (
                <div className="alert py-2 small mb-4 border-0 rounded-3" style={{ backgroundColor: "#fef2f2", color: "#991b1b" }}>
                  <i className="bi bi-exclamation-circle me-2"></i>
                  {error}
                </div>
              )}

              <button 
                type="submit" 
                disabled={busy} 
                className="btn btn-lg w-100 shadow-sm py-3 fw-semibold border-0 rounded-3"
                style={{ backgroundColor: "#0f172a", color: "#ffffff", transition: "background-color 0.2s" }}
                onMouseOver={(e) => e.currentTarget.style.backgroundColor = "#1e293b"}
                onMouseOut={(e) => e.currentTarget.style.backgroundColor = "#0f172a"}
              >
                {busy ? (
                  <span className="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>
                ) : null}
                {busy ? t("common.loading") : t("login.submit")}
              </button>
            </form>
            
            <div className="text-center mt-5 small" style={{ color: "#94a3b8" }}>
              &copy; {new Date().getFullYear()} {settings.portal_name}. All rights reserved.
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}
