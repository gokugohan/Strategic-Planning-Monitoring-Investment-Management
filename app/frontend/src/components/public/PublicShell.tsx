"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { API_BASE } from "@/lib/api";
import { LOCALES, useI18n, type Locale } from "@/lib/i18n";
import { usePublicText } from "@/lib/publicText";
import { useSettings } from "@/lib/settings";

/** Header and footer of the public site: no login, light on data. */
export function PublicShell({ children }: { children: ReactNode }) {
  const { settings } = useSettings();
  const { locale, setLocale } = useI18n();
  const t = usePublicText();

  return (
    <div className="d-flex flex-column min-vh-100 bg-body-tertiary">
      <header className="bg-body border-bottom">
        <div className="container-xl d-flex flex-wrap align-items-center gap-3 py-2">
          <Link href="/public" className="d-flex align-items-center gap-2 text-decoration-none text-body me-auto">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={settings.logo || "/logo.png"} alt="" width={40} height={40} style={{ objectFit: "contain" }} />
            <span className="lh-sm">
              <span className="fw-semibold d-block">{settings.portal_short_name}</span>
              <span className="small text-secondary">{settings.institution}</span>
            </span>
          </Link>
          <nav aria-label={t("openData")} className="d-flex gap-3">
            <Link href="/public" className="text-body">{t("indicators")}</Link>
            <Link href="/public/projects" className="text-body">{t("projects")}</Link>
          </nav>
          <label className="visually-hidden" htmlFor="public-language">
            {t("language")}
          </label>
          <select
            id="public-language"
            className="form-select form-select-sm w-auto"
            value={locale}
            onChange={(e) => setLocale(e.target.value as Locale)}
          >
            {LOCALES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
          <Link href="/login" className="btn btn-sm btn-outline-secondary">
            <i className="bi bi-box-arrow-in-right me-1" aria-hidden="true" />
            {t("staffLogin")}
          </Link>
        </div>
      </header>
      <main className="container-xl py-4 flex-grow-1">{children}</main>
      <footer className="bg-body border-top small text-secondary">
        <div className="container-xl py-3 d-flex flex-wrap gap-3 justify-content-between">
          <span>
            {settings.portal_short_name} · {settings.institution}
          </span>
          <span>
            {t("openData")}:{" "}
            <a href={`${API_BASE}/api/open-data/indicators/?fmt=csv`}>CSV</a> ·{" "}
            <a href={`${API_BASE}/api/open-data/values/?fmt=csv`}>{t("value")} CSV</a> ·{" "}
            <a href={`${API_BASE}/api/open-data/`}>JSON</a>
          </span>
        </div>
      </footer>
    </div>
  );
}
