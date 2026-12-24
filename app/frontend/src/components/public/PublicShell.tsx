"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";

import { API_BASE } from "@/lib/api";
import { LOCALES, useI18n, type Locale } from "@/lib/i18n";
import { usePublicText } from "@/lib/publicText";
import { useSettings } from "@/lib/settings";

import styles from "./public.module.css";

const OFFICIAL_NAME = "Ministério do Planeamento e Investimento Estratégico";

/** Header and footer of the public site: no login, light on data. A page brings
 * its own ``main`` content; the start page also fills the whole width. */
export function PublicShell({ children }: { children: ReactNode }) {
  const { settings } = useSettings();
  const { locale, setLocale, t: phrase } = useI18n();
  const t = usePublicText();
  const path = usePathname();
  const [open, setOpen] = useState(false);
  // Another name set by the administrator is shown as it was entered.
  const institution = settings.institution === OFFICIAL_NAME ? t("institution") : settings.institution;

  const pages = [
    { href: "/public", text: t("results"), here: path === "/public" || path.startsWith("/public/indicators") },
    { href: "/public/projects", text: t("projects"), here: path.startsWith("/public/projects") },
    { href: "/public/about", text: t("about"), here: path === "/public/about" },
  ];

  return (
    <div className="d-flex flex-column min-vh-100">
      <a href="#content" className="skip-link">{t("skip")}</a>
      <header className={styles.header}>
        <div className={styles.strip}>
          <div className="container-xl d-flex align-items-center gap-2 py-1">
            <span className="fw-medium text-white">{phrase("login.country")}</span>
            <label className="visually-hidden" htmlFor="public-language">{t("language")}</label>
            <select id="public-language" className="form-select form-select-sm w-auto ms-auto py-0" value={locale} onChange={(e) => setLocale(e.target.value as Locale)}>
              {LOCALES.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
            </select>
          </div>
        </div>
        <div className="container-xl d-flex flex-wrap align-items-center gap-2 py-2">
          <Link href="/public" className="d-flex align-items-center gap-3 text-decoration-none text-body me-auto" style={{ flex: "1 1 14rem" }}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={settings.logo || "/logo.png"} alt="" width={48} height={48} style={{ objectFit: "contain" }} />
            <span className="lh-sm">
              <span className="fw-semibold d-block">{institution}</span>
              <span className="small text-secondary">{settings.portal_short_name}</span>
            </span>
          </Link>
          <button type="button" className="btn btn-outline-secondary d-lg-none" aria-expanded={open} aria-controls="public-menu" onClick={() => setOpen(!open)}>
            <i className={`bi ${open ? "bi-x-lg" : "bi-list"} me-1`} aria-hidden="true" />
            {t("menu")}
          </button>
          <nav id="public-menu" aria-label={t("menu")} className={`${styles.nav} ${open ? styles.open : ""}`} onClick={() => setOpen(false)}>
            {pages.map((p) => (
              <Link key={p.href} href={p.href} aria-current={p.here ? "page" : undefined}>{p.text}</Link>
            ))}
            <Link href="/login">
              <i className="bi bi-box-arrow-in-right me-1" aria-hidden="true" />
              {t("staffLogin")}
            </Link>
          </nav>
        </div>
      </header>
      <main id="content" tabIndex={-1} className="flex-grow-1">{children}</main>
      <footer className={styles.footer}>
        <div className="container-xl py-4">
          <div className="row g-4">
            <div className="col-md-5">
              <h2>{institution}</h2>
              <p className="mb-0">{settings.portal_name} ({settings.portal_short_name})</p>
              {settings.support_email && (
                <p className="mb-0">{t("contact")}: <a href={`mailto:${settings.support_email}`}>{settings.support_email}</a></p>
              )}
            </div>
            <div className="col-6 col-md-3">
              <h2>{t("aboutSite")}</h2>
              <ul className="list-unstyled mb-0">
                <li><Link href="/public/about">{t("about")}</Link></li>
                <li><Link href="/public/about#privacy">{t("privacy")}</Link></li>
                <li><Link href="/public/about#accessibility">{t("accessibility")}</Link></li>
              </ul>
            </div>
            <div className="col-6 col-md-4">
              <h2>{t("openData")}</h2>
              <OpenDataLinks />
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}

/** The published figures as files. */
export function OpenDataLinks() {
  const t = usePublicText();
  return (
    <ul className="list-unstyled mb-0">
      <li><a href={`${API_BASE}/api/open-data/indicators/?fmt=csv`}>{t("indicatorsCsv")}</a></li>
      <li><a href={`${API_BASE}/api/open-data/values/?fmt=csv`}>{t("valuesCsv")}</a></li>
      <li><a href={`${API_BASE}/api/open-data/projects/?fmt=csv`}>{t("projectsCsv")}</a></li>
      <li><a href={`${API_BASE}/api/open-data/`}>{t("json")}</a></li>
    </ul>
  );
}
