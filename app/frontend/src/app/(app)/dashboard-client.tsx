"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useState, type ReactNode } from "react";

import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { LOCALES, useI18n } from "@/lib/i18n";
import { QUEUE_CHANGED, queue } from "@/lib/offlineQueue";
import { useSettings } from "@/lib/settings";

export default function DashboardLayout({ children }: { children: ReactNode }) {
  const { user, loading, offline, recheck, signOut } = useAuth();
  const { t, locale, setLocale } = useI18n();
  const { settings } = useSettings();
  const router = useRouter();
  const pathname = usePathname();
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  const [unread, setUnread] = useState(0);
  const [unsent, setUnsent] = useState(0); // collected records still on this device
  const [collapsed, setCollapsed] = useState(false); // wide screens: hidden by the user
  const [menuOpen, setMenuOpen] = useState(false); // small screens: open over the page
  const [userOpen, setUserOpen] = useState(false);
  const [langOpen, setLangOpen] = useState(false);
  const [showInfoModal, setShowInfoModal] = useState(false);

  useEffect(() => {
    setMounted(true);
    if (!loading && !user && !offline) router.replace("/login");
  }, [loading, user, offline, router]);

  useEffect(() => {
    if (mounted && user && !offline) {
      const hideInfo = localStorage.getItem("spimis_hide_info");
      if (hideInfo !== "true") {
        setShowInfoModal(true);
      }
    }
  }, [mounted, user, offline]);

  useEffect(() => {
    if (!user || offline) return;
    apiFetch<{ unread: number }>("/api/notifications/unread_count/")
      .then((d) => setUnread(d.unread))
      .catch(() => setUnread(0));
  }, [user, offline, pathname]);

  const userId = user?.id;
  useEffect(() => {
    if (userId === undefined) return;
    const count = () =>
      queue
        .list(userId)
        .then((r) => setUnsent(r.length))
        .catch(() => setUnsent(0));
    count();
    window.addEventListener(QUEUE_CHANGED, count);
    return () => window.removeEventListener(QUEUE_CHANGED, count);
  }, [userId]);

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  if (!loading && !user && offline) {
    return (
      <div className="min-vh-100 d-flex flex-column align-items-center justify-content-center text-center p-4">
        <h1 className="h4">{t("offline.signInTitle")}</h1>
        <p className="text-secondary">{t("offline.signInText")}</p>
        <button type="button" className="btn btn-primary" onClick={recheck}>
          {t("offline.retry")}
        </button>
      </div>
    );
  }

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
      items: [
        { href: "/overview", label: t("nav.dashboard"), icon: "bi-speedometer2" },
        { href: "/overview/programmes", label: t("nav.programmes"), icon: "bi-collection" },
        { href: "/overview/sectors", label: t("nav.sectors"), icon: "bi-pie-chart" },
        { href: "/overview/inclusion", label: t("nav.inclusion"), icon: "bi-people-fill" },
      ],
    },
    {
      header: `1 · ${t("phase.planning")}`,
      items: [
        { href: "/planning/strategy", label: t("nav.planning"), icon: "bi-diagram-3" },
        { href: "/planning/indicators", label: t("nav.indicators"), icon: "bi-graph-up" },
      ],
    },
    {
      header: `2 · ${t("phase.approval")}`,
      items: [
        { href: "/appraisal/proposals", label: t("nav.proposals"), icon: "bi-file-earmark-text" },
        { href: "/appraisal/reviews", label: t("nav.reviewerHub"), icon: "bi-shield-check" },
      ],
    },
    {
      header: `3 · ${t("phase.allocation")}`,
      items: [{ href: "/budget", label: t("nav.budget"), icon: "bi-cash-coin" }],
    },
    {
      header: `4 · ${t("phase.implementation")}`,
      items: [{ href: "/implementation/projects", label: t("nav.projects"), icon: "bi-cone-striped" }],
    },
    {
      header: `5 · ${t("phase.monitoring")}`,
      items: [
        { href: "/monitoring/progress", label: t("nav.me"), icon: "bi-clipboard-data" },
        {
          href: "/monitoring/reporting-periods",
          label: t("nav.reportingPeriods"),
          icon: "bi-calendar-check",
        },
        { href: "/monitoring/collect", label: t("nav.collect"), icon: "bi-cloud-arrow-up" },
        { href: "/monitoring/documents", label: t("nav.documents"), icon: "bi-folder" },
      ],
    },
    {
      header: `6 · ${t("phase.evaluation")}`,
      items: [
        { href: "/evaluation/reports", label: t("nav.reports"), icon: "bi-bar-chart" },
        { href: "/evaluation/map", label: t("nav.map"), icon: "bi-geo-alt" },
      ],
    },
  ];

  const isAdmin = user.is_superuser || user.role_codes.includes("system_admin");
  if (isAdmin) {
    groups.push({
      header: t("admin.section"),
      items: [
        { href: "/admin/users", label: t("nav.adminUsers"), icon: "bi-people" },
        { href: "/admin/permissions", label: t("nav.adminPermissions"), icon: "bi-key" },
        {
          href: "/admin/reference",
          label: t("nav.adminReference"),
          icon: "bi-table",
        },
        {
          href: "/admin/workflows",
          label: t("nav.adminWorkflows"),
          icon: "bi-diagram-2",
        },
        {
          href: "/admin/system-health",
          label: t("nav.adminHealth"),
          icon: "bi-activity",
        },
        {
          href: "/admin/settings",
          label: t("nav.adminSettings"),
          icon: "bi-sliders",
        },
        {
          href: "/admin/audit",
          label: t("nav.adminAudit"),
          icon: "bi-journal-code",
        },
        {
          href: "/admin/recycle-bin",
          label: t("nav.adminRecycleBin"),
          icon: "bi-trash",
        },
        {
          href: "/admin/backups",
          label: t("nav.adminBackups"),
          icon: "bi-cloud-arrow-up",
        },
      ],
    });
  }

  // A page belongs to the menu item whose address it is under. Goals and the
  // results chain are opened from Strategic Planning.
  const under = (href: string) => pathname === href || pathname.startsWith(`${href}/`);
  const isActive = (href: string) => {
    if (href === "/overview") return pathname === href;
    if (href === "/planning/strategy" && (under("/planning/goals") || under("/planning/results-chain")))
      return true;
    return under(href);
  };
  const current = groups.flatMap((g) => g.items).find((i) => isActive(i.href));
  const title = pathname.startsWith("/notifications")
    ? t("nav.notifications")
    : current?.label || t("nav.dashboard");

  // Which SPIMIS lifecycle phase the current screen belongs to.
  const PHASES = [
    { section: "/planning", num: 1, name: t("phase.planning") },
    { section: "/appraisal", num: 2, name: t("phase.approval") },
    { section: "/budget", num: 3, name: t("phase.allocation") },
    { section: "/implementation", num: 4, name: t("phase.implementation") },
    { section: "/monitoring", num: 5, name: t("phase.monitoring") },
    { section: "/evaluation", num: 6, name: t("phase.evaluation") },
  ];
  const phase = PHASES.find((p) => under(p.section));

  return (
    <div className="app-wrapper">
      {menuOpen && <div className="sidebar-backdrop" onClick={() => setMenuOpen(false)} />}
      <aside
        className={`app-sidebar ${collapsed ? "collapsed" : ""} ${menuOpen ? "open" : ""}`}
        // Choosing a page (even the current one) closes the menu on small screens.
        onClick={(e) => (e.target as HTMLElement).closest("a") && setMenuOpen(false)}
      >
        <Link href="/overview" className="brand-link">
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
                      {item.href === "/monitoring/collect" && unsent > 0 && (
                        <span
                          className="badge bg-secondary ms-auto"
                          title={t("offline.unsent", { n: unsent })}
                        >
                          {unsent}
                        </span>
                      )}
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
            onClick={() =>
              window.matchMedia("(max-width: 991px)").matches
                ? setMenuOpen((o) => !o)
                : setCollapsed((c) => !c)
            }
            aria-label="Toggle sidebar"
          >
            <i className="bi bi-list" />
          </button>
          <span className="fw-semibold d-none d-sm-inline">{title}</span>

          <div className="ms-auto d-flex align-items-center gap-2 gap-md-3">
            <Link
              href="/notifications"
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

            <button
              className="navbar-icon-btn"
              onClick={() => setShowInfoModal(true)}
              aria-label="System Information"
            >
              <i className="bi bi-info-circle" />
            </button>

            <div className="position-relative">
              <button
                className="navbar-icon-btn d-flex align-items-center gap-1 fs-6 fw-medium text-uppercase text-decoration-none"
                onClick={() => setLangOpen((o) => !o)}
                aria-label="Language"
              >
                {locale}
              </button>
              {langOpen && (
                <>
                  <div
                    className="position-fixed top-0 start-0 w-100 h-100"
                    style={{ zIndex: 1029 }}
                    onClick={() => setLangOpen(false)}
                  />
                  <div className="user-menu-panel shadow rounded-3 bg-white border position-absolute end-0 mt-2 p-2" style={{ minWidth: "160px", top: "100%", zIndex: 1030 }}>
                    {LOCALES.map((l) => (
                      <button
                        key={l.code}
                        className={`dropdown-item py-2 px-3 d-flex align-items-center gap-3 rounded-2 border-0 bg-transparent text-start w-100 ${locale === l.code ? "bg-primary-subtle text-primary fw-medium" : "text-body-emphasis"}`}
                        onClick={() => {
                          setLocale(l.code as typeof locale);
                          setLangOpen(false);
                        }}
                      >
                        <span className={`small fw-bold ${locale === l.code ? "text-primary" : "text-muted"}`}>{l.code.toUpperCase()}</span>
                        <span>{l.label}</span>
                      </button>
                    ))}
                  </div>
                </>
              )}
            </div>

            <div className="user-menu">
              <button
                className="user-profile-btn d-flex align-items-center gap-2"
                onClick={() => setUserOpen((o) => !o)}
              >
                <div className="avatar-circle bg-primary-subtle text-primary">
                  <i className="bi bi-person-fill" />
                </div>
                <span className="d-none d-md-inline fw-semibold text-truncate" style={{ maxWidth: 140 }}>
                  {user.full_name || user.email.split("@")[0]}
                </span>
                <i className="bi bi-chevron-down small text-muted" />
              </button>
              {userOpen && (
                <>
                  <div
                    className="position-fixed top-0 start-0 w-100 h-100"
                    style={{ zIndex: 1029 }}
                    onClick={() => setUserOpen(false)}
                  />
                  <div className="user-menu-panel shadow rounded-3 bg-white border position-absolute end-0 mt-2 p-0 overflow-hidden" style={{ minWidth: "260px", top: "100%", zIndex: 1030 }}>
                    <div className="bg-primary text-white p-3 d-flex align-items-center gap-3">
                      <div className="avatar-circle-lg bg-white text-primary flex-shrink-0 shadow-sm">
                        <span className="fs-4 fw-bold">{(user.email || user.full_name).charAt(0).toUpperCase()}</span>
                      </div>
                      <div className="min-w-0">
                        <p className="fw-bold mb-0 text-truncate text-white">
                          {user.full_name || "User"}
                        </p>
                        <p className="small mb-0 text-truncate text-white-50">
                          {user.role_codes.length > 0 ? user.role_codes[0].replace("_", " ") : user.email}
                        </p>
                      </div>
                    </div>
                    
                    <div className="py-2">
                      <Link href="/account?tab=profile" className="dropdown-item py-2 d-flex align-items-center gap-3 text-secondary" onClick={() => setUserOpen(false)}>
                        <i className="bi bi-person fs-5" />
                        <span>My Profile</span>
                      </Link>
                      <Link href="/account?tab=security" className="dropdown-item py-2 d-flex align-items-center gap-3 text-secondary" onClick={() => setUserOpen(false)}>
                        <i className="bi bi-gear fs-5" />
                        <span>Account Settings</span>
                      </Link>
                      <Link href="/account?tab=activity" className="dropdown-item py-2 d-flex align-items-center gap-3 text-secondary" onClick={() => setUserOpen(false)}>
                        <i className="bi bi-clock-history fs-5" />
                        <span>Activity Log</span>
                      </Link>
                    </div>

                    <div className="border-top" />
                    
                    <div className="p-2">
                      <button
                        onClick={signOut}
                        className="dropdown-item py-2 text-danger d-flex align-items-center justify-content-center gap-2 fw-medium rounded-2"
                      >
                        <i className="bi bi-box-arrow-right" />
                        Sign Out
                      </button>
                    </div>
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
                  <Link href="/overview" className="text-decoration-none">
                    {t("nav.dashboard")}
                  </Link>
                </li>
                <li className="breadcrumb-item active text-body-emphasis" aria-current="page">
                  {title}
                </li>
              </ol>
            </nav>
            {phase && (
              <span className="badge bg-primary-subtle text-primary-emphasis border border-primary-subtle">
                <i className="bi bi-signpost-split me-1" />
                {t("phase.phase")} {phase.num} · {phase.name}
              </span>
            )}
          </div>
          {offline && !under("/monitoring/collect") ? (
            <div className="card">
              <div className="card-body text-center py-5">
                <h1 className="h5">{t("offline.pageTitle")}</h1>
                <p className="text-secondary">{t("offline.pageText")}</p>
                <Link href="/monitoring/collect" className="btn btn-primary">
                  {t("offline.openCollect")}
                </Link>
              </div>
            </div>
          ) : (
            children
          )}
        </main>

        <footer className="app-footer text-center">
          <div className="fw-medium text-body-emphasis mb-1">
            {settings.portal_short_name} — {settings.portal_tagline}
          </div>
          <div className="text-muted small">
            &copy; {new Date().getFullYear()} {settings.institution || "SPIMIS"}. Version 1.0.0
          </div>
        </footer>
      </div>
      
      {showInfoModal && (
        <>
          <div className="modal-backdrop fade show" style={{ zIndex: 1050 }} onClick={() => setShowInfoModal(false)}></div>
          <div className="modal fade show d-block" tabIndex={-1} style={{ zIndex: 1055 }} aria-hidden="false">
            <div className="modal-dialog modal-dialog-centered modal-lg">
              <div className="modal-content shadow-lg border-0 rounded-4">
                <div className="modal-header bg-primary border-0 rounded-top-4" style={{ backgroundColor: 'var(--bs-primary)' }}>
                  <h5 className="modal-title fw-bold" style={{ color: '#ffffff' }}>
                    <i className="bi bi-info-circle me-2"></i>
                    Welcome to SPIMIS
                  </h5>
                  <button type="button" className="btn-close btn-close-white" onClick={() => setShowInfoModal(false)} aria-label="Close"></button>
                </div>
                <div className="modal-body p-4">
                  <p className="lead fw-medium mb-4">
                    Strategic Planning and Investment Management Information System
                  </p>
                  <p>
                    SPIMIS is a centralized, digital platform developed to streamline the formulation, appraisal, and monitoring of national development initiatives.
                  </p>
                  <p>
                    This system facilitates the alignment of state budgets with the Strategic Development Plan (SDP) and Sustainable Development Goals (SDGs), ensuring transparency, efficiency, and data-driven decision-making across all ministries.
                  </p>
                  <div className="bg-body-tertiary p-3 rounded-3 mt-4 border">
                    <h6 className="fw-bold mb-3"><i className="bi bi-star-fill text-warning me-2"></i>Key Features</h6>
                    <ul className="mb-0">
                      <li className="mb-2"><strong>Strategic Framework:</strong> Align and track SDP and SDG indicators.</li>
                      <li className="mb-2"><strong>Project Management:</strong> Submit and appraise investment proposals.</li>
                      <li><strong>Data Collection:</strong> Monitor progress efficiently across state organizations.</li>
                    </ul>
                  </div>
                </div>
                <div className="modal-footer bg-body-tertiary border-0 rounded-bottom-4 d-flex justify-content-between align-items-center">
                  <div className="form-check">
                    <input 
                      className="form-check-input" 
                      type="checkbox" 
                      id="hideInfoCheck" 
                      defaultChecked={typeof window !== 'undefined' ? localStorage.getItem("spimis_hide_info") === "true" : false}
                      onChange={(e) => {
                        if (e.target.checked) {
                          localStorage.setItem("spimis_hide_info", "true");
                        } else {
                          localStorage.removeItem("spimis_hide_info");
                        }
                      }}
                    />
                    <label className="form-check-label small text-muted user-select-none" htmlFor="hideInfoCheck">
                      Do not show this automatically on startup
                    </label>
                  </div>
                  <button type="button" className="btn btn-primary px-4" onClick={() => setShowInfoModal(false)}>Understood</button>
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
