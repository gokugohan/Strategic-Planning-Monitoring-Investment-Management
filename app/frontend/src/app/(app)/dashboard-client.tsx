"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useState, type ReactNode } from "react";

import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAsk } from "@/lib/ask";
import { LOCALES, useI18n } from "@/lib/i18n";
import { QUEUE_CHANGED, queue } from "@/lib/offlineQueue";
import { PageNameContext } from "@/lib/pageName";
import { usePublicText } from "@/lib/publicText";
import { useSettings } from "@/lib/settings";
import { AccessNotice } from "@/components/AccessNotice";
import { AskProvider } from "@/components/AskProvider";
import { PasswordForm } from "@/components/auth/PasswordForm";
import { Modal } from "@/components/Modal";
import packageInfo from "../../../package.json";

export default function DashboardLayout({ children }: { children: ReactNode }) {
  return (
    <AskProvider>
      <Shell>{children}</Shell>
    </AskProvider>
  );
}

function Shell({ children }: { children: ReactNode }) {
  const { leave } = useAsk();
  const [pageName, setPageName] = useState(""); // the open record or subpage
  const { user, loading, offline, recheck, signOut } = useAuth();
  const { t, locale, setLocale } = useI18n();
  const pub = usePublicText();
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
    const count = () =>
      apiFetch<{ unread: number }>("/api/notifications/unread_count/")
        .then((d) => setUnread(d.unread))
        .catch(() => setUnread(0));
    count();
    window.addEventListener("spimis:notifications", count);
    return () => window.removeEventListener("spimis:notifications", count);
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
    if (!menuOpen && !userOpen && !langOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setMenuOpen(false);
      setUserOpen(false);
      setLangOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen, userOpen, langOpen]);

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

  const isAdmin = user.is_superuser || user.role_codes.includes("system_admin");

  if (user.must_change_password && !offline) {
    return (
      <Standalone title={t("firstPassword.title")} text={t("firstPassword.text")} onSignOut={signOut}>
        <PasswordForm onChanged={recheck} />
      </Standalone>
    );
  }
  if (settings.maintenance_mode && !isAdmin && !offline) {
    return (
      <Standalone title={t("maintenance.title")} text={t("maintenance.text")} onSignOut={signOut} />
    );
  }

  // Sidebar follows the SPIMIS lifecycle: Planning → Approval → Allocation →
  // Implementation → Monitoring → Evaluation.
  const groups = [
    {
      header: t("phase.overview"),
      items: [
        { href: "/overview", label: t("nav.dashboard"), icon: "bi-speedometer2" },
        { href: "/overview/programmes", label: t("nav.programmes"), icon: "bi-collection" },
        { href: "/overview/sectors", label: t("nav.sectors"), icon: "bi-pie-chart" },
        { href: "/overview/compare", label: t("Compare years"), icon: "bi-arrow-left-right" },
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
        ...(user.permissions?.indicator_review?.edit
          ? [{ href: "/monitoring/review", label: t("Data review"), icon: "bi-check2-square" }]
          : []),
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
          href: "/admin/official-data",
          label: t("Official data"),
          icon: "bi-database",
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

  // Auditors read the whole audit log.
  if (!isAdmin && user.role_codes.includes("auditor")) {
    groups.push({
      header: t("admin.section"),
      items: [{ href: "/admin/audit", label: t("nav.adminAudit"), icon: "bi-journal-code" }],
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
    : pathname.startsWith("/account")
      ? t("account.title")
      : pathname === "/help"
        ? t("shell.help")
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

  const noAccess = under("/admin") && !current;

  return (
    <div className="app-wrapper">
      <PageTitle title={`${pageName || title} - ${settings.portal_short_name}`} />
      <a className="skip-link" href="#content">
        {t("shell.skip")}
      </a>
      {menuOpen && <div className="sidebar-backdrop" onClick={() => setMenuOpen(false)} />}
      <aside
        aria-label={t("shell.menu")}
        className={`app-sidebar ${collapsed ? "collapsed" : ""} ${menuOpen ? "open" : ""}`}
        // Choosing a page (even the current one) closes the menu on small screens.
        onClick={(e) => (e.target as HTMLElement).closest("a") && setMenuOpen(false)}
      >
        <Link href="/overview" className="brand-link">
          <img src={settings.logo || "/logo.png"} alt="" style={{ height: "64px", width: "64px", objectFit: "contain", flexShrink: 0, marginBottom: "0.5rem" }} />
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
                      aria-current={isActive(item.href) ? "page" : undefined}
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
            aria-label={t("shell.toggleMenu")}
          >
            <i className="bi bi-list" />
          </button>
          <span className="fw-semibold d-none d-sm-inline">{title}</span>

          <div className="ms-auto d-flex align-items-center gap-2 gap-md-3">
            <Link
              href="/notifications"
              className="navbar-icon-btn position-relative text-decoration-none"
              aria-label={t("shell.notifications", { n: unread })}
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
                aria-label={theme === "dark" ? t("shell.light") : t("shell.dark")}
              >
                {theme === "dark" ? <i className="bi bi-sun" /> : <i className="bi bi-moon-stars" />}
              </button>
            )}

            <Link
              href="/help"
              className="navbar-icon-btn text-decoration-none"
              aria-label={t("shell.help")}
              title={t("shell.help")}
            >
              <i className="bi bi-question-circle" />
            </Link>

            <button
              className="navbar-icon-btn"
              onClick={() => setShowInfoModal(true)}
              aria-label={t("shell.about")}
            >
              <i className="bi bi-info-circle" />
            </button>

            <div className="position-relative">
              <button
                className="navbar-icon-btn d-flex align-items-center gap-1 fs-6 fw-medium text-uppercase text-decoration-none"
                onClick={() => setLangOpen((o) => !o)}
                aria-label={`${locale.toUpperCase()}: ${t("shell.language")}`}
                aria-expanded={langOpen}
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
                        lang={l.code}
                        aria-pressed={locale === l.code}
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
                aria-label={`${user.full_name || user.email}: ${t("shell.account")}`}
                aria-expanded={userOpen}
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
                          {user.full_name || user.email}
                        </p>
                        <p className="small mb-0 text-truncate text-white">
                          {user.role_codes.map((r) => t(`role.${r}`)).join(", ") || user.email}
                        </p>
                      </div>
                    </div>
                    
                    <div className="py-2">
                      <Link href="/account?tab=profile" className="dropdown-item py-2 d-flex align-items-center gap-3 text-secondary" onClick={() => setUserOpen(false)}>
                        <i className="bi bi-person fs-5" />
                        <span>{t("shell.profile")}</span>
                      </Link>
                      <Link href="/account?tab=security" className="dropdown-item py-2 d-flex align-items-center gap-3 text-secondary" onClick={() => setUserOpen(false)}>
                        <i className="bi bi-gear fs-5" />
                        <span>{t("shell.security")}</span>
                      </Link>
                      <Link href="/account?tab=activity" className="dropdown-item py-2 d-flex align-items-center gap-3 text-secondary" onClick={() => setUserOpen(false)}>
                        <i className="bi bi-clock-history fs-5" />
                        <span>{t("shell.activity")}</span>
                      </Link>
                    </div>

                    <div className="border-top" />
                    
                    <div className="p-2">
                      <button
                        onClick={() => leave(signOut)}
                        className="dropdown-item py-2 text-danger d-flex align-items-center justify-content-center gap-2 fw-medium rounded-2"
                      >
                        <i className="bi bi-box-arrow-right" />
                        {t("nav.signOut")}
                      </button>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        </nav>

        <main className="app-main" id="content" tabIndex={-1}>
          <div className="content-header">
            <nav aria-label={t("shell.home")}>
              <ol className="breadcrumb mb-0 small">
                {pathname !== "/overview" && (
                  <li className="breadcrumb-item">
                    <Link href="/overview" className="text-decoration-none">
                      {t("shell.home")}
                    </Link>
                  </li>
                )}
                {pageName && (
                  <li className="breadcrumb-item">
                    {current ? (
                      <Link href={current.href} className="text-decoration-none">{title}</Link>
                    ) : (
                      title
                    )}
                  </li>
                )}
                <li className="breadcrumb-item active text-body-emphasis" aria-current="page">
                  {pageName || title}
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
          {settings.maintenance_mode && (
            <div className="alert alert-warning py-2" role="status">
              {t("maintenance.admin")}
            </div>
          )}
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
          ) : noAccess ? (
            <div className="alert alert-warning" role="alert">{t("You do not have access to this page.")}</div>
          ) : (
            <>
              <AccessNotice />
              <PageNameContext.Provider value={setPageName}>{children}</PageNameContext.Provider>
            </>
          )}
        </main>

        <footer className="app-footer text-center">
          <div className="fw-medium text-body-emphasis mb-1">
            {settings.portal_short_name} — {settings.portal_tagline}
          </div>
          <div className="text-muted small">
            &copy; {new Date().getFullYear()} {settings.institution || settings.portal_short_name} ·{" "}
            {t("shell.version", { v: packageInfo.version })}
          </div>
          <div className="text-muted small">
            {pub("noticeTitle")} {pub("noticeText")}
          </div>
        </footer>
      </div>
      
      {showInfoModal && (
        <Modal
          title={t("shell.welcome", { name: settings.portal_short_name })}
          onClose={() => setShowInfoModal(false)}
          footer={
            <button type="button" className="btn btn-primary" onClick={() => setShowInfoModal(false)}>
              {t("shell.understood")}
            </button>
          }
        >
          <p>{t("shell.welcomeText")}</p>
          <ul>
            <li>{t("shell.welcomePlan")}</li>
            <li>{t("shell.welcomeInvest")}</li>
            <li>{t("shell.welcomeMonitor")}</li>
          </ul>
          <div className="form-check">
            <input
              className="form-check-input"
              type="checkbox"
              id="hideInfoCheck"
              defaultChecked={localStorage.getItem("spimis_hide_info") === "true"}
              onChange={(e) => {
                if (e.target.checked) localStorage.setItem("spimis_hide_info", "true");
                else localStorage.removeItem("spimis_hide_info");
              }}
            />
            <label className="form-check-label" htmlFor="hideInfoCheck">
              {t("shell.welcomeHide")}
            </label>
          </div>
        </Modal>
      )}
    </div>
  );
}

/** The browser tab in the person's language; the server only knows English. */
function PageTitle({ title }: { title: string }) {
  useEffect(() => {
    const set = () => {
      if (document.title !== title) document.title = title;
    };
    set();
    // Next.js may still write its own title after a page has opened.
    const watch = new MutationObserver(set);
    watch.observe(document.head, { childList: true, subtree: true, characterData: true });
    return () => watch.disconnect();
  }, [title]);
  return null;
}

/** A page without the menu, for when nothing else may be used yet. */
function Standalone({
  title,
  text,
  onSignOut,
  children,
}: {
  title: string;
  text: string;
  onSignOut: () => void;
  children?: ReactNode;
}) {
  const { t } = useI18n();
  return (
    <main className="min-vh-100 d-flex align-items-center justify-content-center p-3">
      <div className="card w-100" style={{ maxWidth: 480 }}>
        <div className="card-body">
          <h1 className="h4">{title}</h1>
          <p className="text-secondary">{text}</p>
          {children}
          <button type="button" className="btn btn-link px-0 mt-2" onClick={onSignOut}>
            {t("nav.signOut")}
          </button>
        </div>
      </div>
    </main>
  );
}
