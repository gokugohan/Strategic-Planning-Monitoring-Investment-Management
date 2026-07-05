"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useState, type ReactNode } from "react";

import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { LOCALES, useI18n } from "@/lib/i18n";
import { useSettings } from "@/lib/settings";

export default function DashboardLayout({ children }: { children: ReactNode }) {
  const { user, loading, signOut } = useAuth();
  const { t, locale, setLocale } = useI18n();
  const { settings } = useSettings();
  const router = useRouter();
  const pathname = usePathname();
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  const [unread, setUnread] = useState(0);
  const [collapsed, setCollapsed] = useState(false);
  const [userOpen, setUserOpen] = useState(false);

  useEffect(() => {
    setMounted(true);
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  useEffect(() => {
    if (!user) return;
    apiFetch<{ unread: number }>("/api/notifications/unread_count/")
      .then((d) => setUnread(d.unread))
      .catch(() => setUnread(0));
  }, [user, pathname]);

  if (loading || !user) {
    return (
      <div className="min-vh-100 d-flex align-items-center justify-content-center text-secondary">
        {t("common.loading")}
      </div>
    );
  }

  // Sidebar follows the SPIMIS lifecycle: Planning → Approval → Allocation →
  // Monitoring → Evaluation (Implementation has no screen yet).
  const groups = [
    {
      header: t("phase.overview"),
      items: [{ href: "/dashboard", label: t("nav.dashboard"), icon: "bi-speedometer2" }],
    },
    {
      header: `1 · ${t("phase.planning")}`,
      items: [
        { href: "/dashboard/planning", label: t("nav.planning"), icon: "bi-diagram-3" },
        { href: "/dashboard/indicators", label: t("nav.indicators"), icon: "bi-graph-up" },
      ],
    },
    {
      header: `2 · ${t("phase.approval")}`,
      items: [
        { href: "/dashboard/proposals", label: t("nav.proposals"), icon: "bi-file-earmark-text" },
        { href: "/dashboard/reviewer-hub", label: "Reviewer Hub", icon: "bi-shield-check" },
      ],
    },
    {
      header: `3 · ${t("phase.allocation")}`,
      items: [{ href: "/dashboard/budget", label: t("nav.budget"), icon: "bi-cash-coin" }],
    },
    {
      header: `5 · ${t("phase.monitoring")}`,
      items: [
        { href: "/dashboard/me", label: t("nav.me"), icon: "bi-clipboard-data" },
        { href: "/dashboard/collect", label: t("nav.collect"), icon: "bi-cloud-arrow-up" },
        { href: "/dashboard/documents", label: t("nav.documents"), icon: "bi-folder" },
      ],
    },
    {
      header: `6 · ${t("phase.evaluation")}`,
      items: [
        { href: "/dashboard/reports", label: t("nav.reports"), icon: "bi-bar-chart" },
        { href: "/dashboard/map", label: t("nav.map"), icon: "bi-geo-alt" },
      ],
    },
  ];

  const isAdmin = user.is_superuser || user.role_codes.includes("system_admin");
  if (isAdmin) {
    groups.push({
      header: t("admin.section"),
      items: [
        { href: "/dashboard/admin/users", label: t("nav.adminUsers"), icon: "bi-people" },
        {
          href: "/dashboard/admin/reference",
          label: t("nav.adminReference"),
          icon: "bi-table",
        },
        {
          href: "/dashboard/admin/workflows",
          label: t("nav.adminWorkflows"),
          icon: "bi-diagram-2",
        },
        {
          href: "/dashboard/administration",
          label: "System Health",
          icon: "bi-activity",
        },
        {
          href: "/dashboard/admin/settings",
          label: "Portal Settings",
          icon: "bi-sliders",
        },
        {
          href: "/dashboard/admin/audit",
          label: "Audit Log",
          icon: "bi-journal-code",
        },
        {
          href: "/dashboard/admin/recycle-bin",
          label: "Recycle Bin",
          icon: "bi-trash",
        },
      ],
    });
  }

  const allItems = groups.flatMap((g) => g.items);
  const current =
    allItems.find((i) => pathname === i.href) ||
    allItems.filter((i) => i.href !== "/dashboard" && pathname.startsWith(i.href)).at(0);
  const title = pathname.startsWith("/dashboard/notifications")
    ? t("nav.notifications")
    : current?.label || t("nav.dashboard");

  const isActive = (href: string) =>
    pathname === href || (href !== "/dashboard" && pathname.startsWith(href));

  // Which SPIMIS lifecycle phase the current screen belongs to.
  const PHASE_BY_PREFIX: { prefix: string; num: number; name: string }[] = [
    { prefix: "/dashboard/planning", num: 1, name: t("phase.planning") },
    { prefix: "/dashboard/indicators", num: 1, name: t("phase.planning") },
    { prefix: "/dashboard/proposals", num: 2, name: t("phase.approval") },
    { prefix: "/dashboard/budget", num: 3, name: t("phase.allocation") },
    { prefix: "/dashboard/me", num: 5, name: t("phase.monitoring") },
    { prefix: "/dashboard/collect", num: 5, name: t("phase.monitoring") },
    { prefix: "/dashboard/documents", num: 5, name: t("phase.monitoring") },
    { prefix: "/dashboard/reports", num: 6, name: t("phase.evaluation") },
    { prefix: "/dashboard/map", num: 6, name: t("phase.evaluation") },
  ];
  const phase = PHASE_BY_PREFIX.find((p) => pathname.startsWith(p.prefix));

  return (
    <div className="app-wrapper">
      <aside className={`app-sidebar ${collapsed ? "collapsed" : ""}`}>
        <Link href="/dashboard" className="brand-link">
          {settings.logo || true ? (
            <img src={settings.logo || "/logo.png"} alt="Logo" style={{ height: "64px", width: "64px", objectFit: "contain", flexShrink: 0, marginBottom: "0.5rem" }} />
          ) : null}
          <span className="brand-text">
            <span className="brand-title">{settings.portal_short_name}</span>
            {settings.institution && (
              <span className="brand-institution">{settings.institution}</span>
            )}
          </span>
        </Link>
        <ul className="sidebar-nav">
          {groups.map((group) => (
            <li key={group.header}>
              <p className="nav-header">{group.header}</p>
              <ul className="list-unstyled mb-0">
                {group.items.map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className={`side-link ${isActive(item.href) ? "active" : ""}`}
                    >
                      <i className={`bi ${item.icon}`} />
                      <span>{item.label}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      </aside>

      <div className="app-content-wrapper">
        <nav className="app-navbar">
          <button
            className="navbar-icon-btn"
            onClick={() => setCollapsed((c) => !c)}
            aria-label="Toggle sidebar"
          >
            <i className="bi bi-list" />
          </button>
          <span className="fw-semibold d-none d-sm-inline">{title}</span>

          <div className="ms-auto d-flex align-items-center gap-2 gap-md-3">
            <Link
              href="/dashboard/notifications"
              className="navbar-icon-btn position-relative text-decoration-none"
              aria-label="Notifications"
            >
              <i className="bi bi-bell" />
              {unread > 0 && (
                <span className="position-absolute top-0 start-100 translate-middle badge rounded-pill bg-danger">
                  {unread}
                </span>
              )}
            </Link>

            {mounted && (
              <button
                className="navbar-icon-btn"
                onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                aria-label="Toggle dark mode"
              >
                {theme === "dark" ? <i className="bi bi-sun" /> : <i className="bi bi-moon-stars" />}
              </button>
            )}

            <select
              value={locale}
              onChange={(e) => setLocale(e.target.value as typeof locale)}
              className="form-select form-select-sm"
              style={{ width: "auto" }}
              aria-label="Language"
            >
              {LOCALES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>

            <div className="user-menu">
              <button
                className="btn btn-sm btn-light d-flex align-items-center gap-2"
                onClick={() => setUserOpen((o) => !o)}
              >
                <i className="bi bi-person-circle fs-5" />
                <span className="d-none d-md-inline text-truncate" style={{ maxWidth: 140 }}>
                  {user.full_name || user.email}
                </span>
                <i className="bi bi-caret-down-fill small" />
              </button>
              {userOpen && (
                <>
                  <div
                    className="position-fixed top-0 start-0 w-100 h-100"
                    style={{ zIndex: 1029 }}
                    onClick={() => setUserOpen(false)}
                  />
                  <div className="user-menu-panel p-3">
                    <p className="fw-semibold mb-0 text-truncate">
                      {user.full_name || user.email}
                    </p>
                    <p className="text-secondary small mb-2 text-truncate">{user.email}</p>
                    <p className="small mb-1">
                      <span className="text-secondary">{t("dashboard.ministry")}:</span>{" "}
                      {user.ministry_name ?? "—"}
                    </p>
                    <div className="mb-2">
                      {user.role_codes.map((r) => (
                        <span key={r} className="badge bg-secondary me-1 mb-1">
                          {r}
                        </span>
                      ))}
                    </div>
                    <button
                      onClick={signOut}
                      className="btn btn-outline-secondary btn-sm w-100"
                    >
                      <i className="bi bi-box-arrow-right me-1" />
                      {t("nav.signOut")}
                    </button>
                  </div>
                </>
              )}
            </div>
          </div>
        </nav>

        <main className="app-main">
          <div className="content-header">
            <nav aria-label="breadcrumb">
              <ol className="breadcrumb mb-0 small">
                <li className="breadcrumb-item">
                  <Link href="/dashboard" className="text-decoration-none">
                    {t("nav.dashboard")}
                  </Link>
                </li>
                <li className="breadcrumb-item active" aria-current="page">
                  {title}
                </li>
              </ol>
            </nav>
            {phase && (
              <span className="badge bg-primary-subtle text-primary-emphasis border border-primary-subtle">
                <i className="bi bi-signpost-split me-1" />
                Phase {phase.num} · {phase.name}
              </span>
            )}
          </div>
          {children}
        </main>

        <footer className="app-footer text-center">
          <div className="fw-medium text-dark mb-1">
            {settings.portal_short_name} — {settings.portal_tagline}
          </div>
          <div className="text-muted small">
            &copy; {new Date().getFullYear()} {settings.institution || "SPIMIS"}. Version 1.0.0
          </div>
        </footer>
      </div>
    </div>
  );
}
