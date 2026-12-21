"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip as RechartsTooltip,
  ResponsiveContainer, PieChart, Pie, Cell, CartesianGrid, Legend,
  RadialBarChart, RadialBar,
} from "recharts";

import ExportButtons from "@/components/export/ExportButtons";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

// ── Types ──────────────────────────────────────────────────────────────────────
interface Summary {
  counts: { strategic_goals: number; indicators: number; proposals: number; allocations: number };
  goals_by_framework: { framework: string; label: string; count: number }[];
  proposals_by_state: { state: string; label: string; count: number }[];
  budget: { allocated: string; spent: string; execution_rate: number | null };
  phases: {
    planning: { goals: number; indicators: number };
    approval: { pending: number };
    allocation: { allocations: number; allocated: string };
    monitoring: { tracked: number; total: number; execution_rate: number | null };
    evaluation: { reports: number };
  };
  actions: { key: string; label: string; count: number; href: string; level: string }[];
}

interface SdpGoal {
  id: number; code: string; title: string; status: string; status_label: string;
  target_year: number | null; indicator_count: number; actuals_recorded: number; ministry: string | null;
}
interface SdpData {
  framework: string; total_goals: number;
  goals: SdpGoal[];
  status_summary: { status: string; count: number }[];
}

interface SdgGoal {
  id: number; code: string; title: string; status: string;
  indicator_count: number; actuals_recorded: number; icon: string; color: string;
}
interface SdgData {
  framework: string; total_goals: number; goals_with_actuals: number; coverage_pct: number;
  goals: SdgGoal[];
}

// ── Constants ──────────────────────────────────────────────────────────────────
const COLORS = ["#ce1126", "#fecb00", "#10b981", "#3b82f6", "#8b5cf6", "#64748b", "#f59e0b", "#06b6d4"];

const STATUS_COLOR: Record<string, string> = {
  on_track: "#10b981", at_risk: "#f59e0b", delayed: "#ef4444",
  completed: "#3b82f6", draft: "#94a3b8", cancelled: "#64748b",
};

function money(v: string | number) { return Number(v).toLocaleString(); }

// ── Custom Tooltip ─────────────────────────────────────────────────────────────
function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-white border shadow rounded px-3 py-2 small">
      <p className="fw-semibold mb-1">{label}</p>
      {payload.map((p: any, i: number) => (
        <p key={i} className="mb-0" style={{ color: p.fill || p.color }}>
          {p.name}: <strong>{p.value}</strong>
        </p>
      ))}
    </div>
  );
}

// ── SDP Tab ────────────────────────────────────────────────────────────────────
function SdpTab() {
  const [data, setData] = useState<SdpData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<SdpData>("/api/dashboard/sdp/")
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-center py-5"><div className="spinner-border text-primary" /></div>;
  if (!data) return <div className="alert alert-warning">Could not load SDP data.</div>;

  const pillars = [
    { label: "Social Capital", color: "#3b82f6", goals: data.goals.filter(g => g.code === "SDP-2" || g.code === "SDP-3") },
    { label: "Economic Growth", color: "#10b981", goals: data.goals.filter(g => g.code === "SDP-1") },
    { label: "Infrastructure", color: "#f59e0b", goals: data.goals.filter(g => g.code === "SDP-4") },
  ];

  const barData = data.goals.map(g => ({
    name: g.code,
    title: g.title,
    Indicators: g.indicator_count,
    "Actuals Recorded": g.actuals_recorded,
    fill: STATUS_COLOR[g.status] || "#6c757d",
  }));

  const statusPieData = data.status_summary.map((s, i) => ({ ...s, fill: Object.values(STATUS_COLOR)[i] || "#6c757d" }));

  return (
    <div>
      {/* Header Banner */}
      <div className="rounded-3 p-4 mb-4 text-white d-flex align-items-center justify-content-between"
        style={{ background: "linear-gradient(135deg, #1e3a5f 0%, #2563eb 100%)" }}>
        <div>
          <h2 className="h4 fw-bold mb-1">Strategic Development Plan 2011–2030</h2>
          <p className="mb-0 opacity-75 small">National development framework for Timor-Leste's long-term vision</p>
        </div>
        <div className="text-end">
          <div className="fs-1 fw-bold lh-1">{data.total_goals}</div>
          <div className="small opacity-75">Strategic Goals</div>
        </div>
      </div>

      {/* Pillar Cards */}
      <div className="row g-3 mb-4">
        {pillars.map(p => (
          <div key={p.label} className="col-12 col-md-4">
            <div className="card border-0 shadow-sm h-100" style={{ borderLeft: `4px solid ${p.color}` }}>
              <div className="card-body">
                <div className="fw-semibold text-secondary small text-uppercase mb-2">{p.label}</div>
                {p.goals.map(g => (
                  <div key={g.id} className="mb-2">
                    <div className="d-flex justify-content-between align-items-center mb-1">
                      <span className="small fw-medium">{g.code}</span>
                      <span className="badge rounded-pill px-2" style={{ background: STATUS_COLOR[g.status] + "22", color: STATUS_COLOR[g.status], border: `1px solid ${STATUS_COLOR[g.status]}44` }}>
                        {g.status_label}
                      </span>
                    </div>
                    <div className="text-muted small text-truncate">{g.title}</div>
                    <div className="progress mt-1" style={{ height: 4 }}>
                      <div className="progress-bar" style={{ width: `${g.indicator_count > 0 ? Math.min((g.actuals_recorded / g.indicator_count) * 100, 100) : 0}%`, backgroundColor: p.color }} />
                    </div>
                    <div className="d-flex justify-content-between mt-1" style={{ fontSize: "0.72rem", color: "#94a3b8" }}>
                      <span>{g.actuals_recorded} actuals</span>
                      <span>{g.indicator_count} indicators</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Charts Row */}
      <div className="row g-4">
        <div className="col-12 col-xl-8">
          <div className="card border-0 shadow-sm h-100">
            <div className="card-body">
              <h3 className="h6 fw-bold text-secondary text-uppercase mb-3">Indicator Coverage per Goal</h3>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={barData} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <RechartsTooltip content={<CustomTooltip />} />
                  <Legend />
                  <Bar dataKey="Indicators" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Actuals Recorded" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
        <div className="col-12 col-xl-4">
          <div className="card border-0 shadow-sm h-100">
            <div className="card-body">
              <h3 className="h6 fw-bold text-secondary text-uppercase mb-3">Goals by Status</h3>
              {statusPieData.length > 0 ? (
                <>
                  <ResponsiveContainer width="100%" height={180}>
                    <PieChart>
                      <Pie data={statusPieData} dataKey="count" nameKey="status" cx="50%" cy="50%" innerRadius={50} outerRadius={75} paddingAngle={3}>
                        {statusPieData.map((entry, i) => <Cell key={i} fill={entry.fill} />)}
                      </Pie>
                      <RechartsTooltip content={<CustomTooltip />} />
                    </PieChart>
                  </ResponsiveContainer>
                  <ul className="list-unstyled mb-0 mt-2">
                    {statusPieData.map((s, i) => (
                      <li key={i} className="d-flex justify-content-between small border-bottom py-1">
                        <span><span className="d-inline-block rounded-circle me-2" style={{ width: 8, height: 8, backgroundColor: s.fill }} />{s.status}</span>
                        <strong>{s.count}</strong>
                      </li>
                    ))}
                  </ul>
                </>
              ) : (
                <div className="text-muted small fst-italic py-5 text-center">No status data yet.</div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

// ── SDG Tab ────────────────────────────────────────────────────────────────────
function SdgTab() {
  const [data, setData] = useState<SdgData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<SdgData>("/api/dashboard/sdg/")
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-center py-5"><div className="spinner-border text-primary" /></div>;
  if (!data) return <div className="alert alert-warning">Could not load SDG data.</div>;

  const coverageBarData = data.goals.map(g => ({
    name: g.code.replace("SDG-", ""),
    Indicators: g.indicator_count,
    Actuals: g.actuals_recorded,
    color: g.color,
  }));

  return (
    <div>
      {/* Header Banner */}
      <div className="rounded-3 p-4 mb-4 text-white d-flex align-items-center justify-content-between"
        style={{ background: "linear-gradient(135deg, #1a5276 0%, #16a085 100%)" }}>
        <div>
          <h2 className="h4 fw-bold mb-1">Sustainable Development Goals — 2030 Agenda</h2>
          <p className="mb-0 opacity-75 small">Alignment of national programs with the UN SDG framework</p>
        </div>
        <div className="text-end">
          <div className="fs-1 fw-bold lh-1">{data.coverage_pct}%</div>
          <div className="small opacity-75">SDG Coverage</div>
        </div>
      </div>

      {/* Summary Stats */}
      <div className="row g-3 mb-4">
        {[
          { label: "Total SDG Goals", value: data.total_goals, icon: "bi-globe", color: "#3b82f6" },
          { label: "Goals with Data", value: data.goals_with_actuals, icon: "bi-bar-chart-fill", color: "#10b981" },
          { label: "Goals Pending Data", value: data.total_goals - data.goals_with_actuals, icon: "bi-hourglass-split", color: "#f59e0b" },
          { label: "Coverage", value: `${data.coverage_pct}%`, icon: "bi-pie-chart-fill", color: "#8b5cf6" },
        ].map(s => (
          <div key={s.label} className="col-6 col-xl-3">
            <div className="card border-0 shadow-sm h-100">
              <div className="card-body d-flex align-items-center gap-3">
                <div className="rounded-circle d-flex align-items-center justify-content-center flex-shrink-0"
                  style={{ width: 46, height: 46, background: s.color + "18" }}>
                  <i className={`bi ${s.icon} fs-5`} style={{ color: s.color }} />
                </div>
                <div>
                  <div className="fw-bold fs-4 lh-1">{s.value}</div>
                  <div className="text-secondary small">{s.label}</div>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* SDG Goal Grid */}
      <div className="card border-0 shadow-sm mb-4">
        <div className="card-body">
          <h3 className="h6 fw-bold text-secondary text-uppercase mb-3">SDG Alignment Matrix</h3>
          <div className="row g-2">
            {data.goals.map(g => (
              <div key={g.id} className="col-6 col-sm-4 col-md-3 col-xl-2">
                <div className="rounded-2 p-2 text-white text-center position-relative overflow-hidden"
                  style={{ background: g.color, minHeight: "80px" }}>
                  <div style={{ fontSize: "1.5rem" }}>{g.icon}</div>
                  <div className="fw-bold" style={{ fontSize: "0.7rem", lineHeight: 1.2 }}>{g.code}</div>
                  <div style={{ fontSize: "0.62rem", opacity: 0.85, lineHeight: 1.2 }} className="mt-1 text-truncate">{g.title}</div>
                  {g.actuals_recorded > 0 && (
                    <div className="position-absolute top-0 end-0 m-1">
                      <span className="badge bg-white text-success rounded-circle p-0 d-flex align-items-center justify-content-center" style={{ width: 16, height: 16, fontSize: "0.6rem" }}>
                        <i className="bi bi-check" />
                      </span>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
          <div className="d-flex gap-3 mt-3 small text-muted">
            <span><i className="bi bi-check-circle-fill text-success me-1" />Has indicator actuals</span>
            <span className="opacity-50">No checkmark = pending data entry</span>
          </div>
        </div>
      </div>

      {/* Indicator Coverage Bar Chart */}
      <div className="card border-0 shadow-sm">
        <div className="card-body">
          <h3 className="h6 fw-bold text-secondary text-uppercase mb-3">Indicator Coverage by SDG</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={coverageBarData} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} label={{ value: "SDG #", position: "insideBottom", offset: -2, fontSize: 11 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <RechartsTooltip content={<CustomTooltip />} />
              <Legend />
              <Bar dataKey="Indicators" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Actuals" fill="#10b981" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}

// ── Main Dashboard Page ────────────────────────────────────────────────────────
export default function DashboardPage() {
  const { user } = useAuth();
  const { t } = useI18n();
  const pageRef = useRef<HTMLDivElement>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState("overview");

  useEffect(() => {
    apiFetch<Summary>("/api/dashboard/summary/")
      .then(setSummary)
      .catch(() => setSummary(null))
      .finally(() => setLoading(false));
  }, []);

  if (!user) return null;

  const stats = summary ? [
    { label: t("dashboard.stats.goals"), value: summary.counts.strategic_goals, bg: "bg-primary", icon: "bi-diagram-3", href: "/dashboard/planning" },
    { label: t("dashboard.stats.indicators"), value: summary.counts.indicators, bg: "bg-success", icon: "bi-graph-up", href: "/dashboard/indicators" },
    { label: t("dashboard.stats.proposals"), value: summary.counts.proposals, bg: "bg-warning", icon: "bi-file-earmark-text", href: "/dashboard/proposals" },
    { label: t("dashboard.stats.allocations"), value: summary.counts.allocations, bg: "bg-info", icon: "bi-cash-coin", href: "/dashboard/budget" },
  ] : [];

  const rate = summary?.budget.execution_rate ?? 0;
  const budgetData = [{
    name: "Budget",
    Spent: Number(summary?.budget.spent || 0),
    Remaining: Number(summary?.budget.allocated || 0) - Number(summary?.budget.spent || 0),
  }];

  const actionBg: Record<string, string> = {
    info: "bg-info-subtle text-info-emphasis",
    warning: "bg-warning-subtle text-warning-emphasis",
    danger: "bg-danger-subtle text-danger-emphasis",
  };

  const tabs = [
    { id: "overview", label: "National Overview", icon: "bi-grid-1x2" },
    { id: "sdp", label: "SDP 2011–2030", icon: "bi-bar-chart-steps" },
    { id: "sdg", label: "SDG Goals", icon: "bi-globe" },
  ];

  return (
    <div ref={pageRef}>
      {/* Page Header */}
      <div className="d-flex flex-wrap align-items-center justify-content-between mb-4 gap-2">
        <div>
          <h1 className="h3 fw-semibold mb-1">{t("dashboard.welcome")}, {user.full_name || user.email}</h1>
          <p className="text-muted mb-0 small">Ministry of Planning and Strategic Investment — Executive Dashboard</p>
        </div>
        <div className="d-flex flex-wrap gap-2">
          <span className="badge bg-white text-dark border p-2">
            {t("dashboard.ministry")}: {user.ministry_name ?? "—"}
          </span>
          <span className="badge bg-white text-dark border p-2">
            {t("dashboard.scope")}:{" "}
            {user.has_national_scope ? t("dashboard.scope.national") : t("dashboard.scope.ministry")}
          </span>
          <ExportButtons target={pageRef} title="Executive dashboard" />
        </div>
      </div>

      {loading ? (
        <div className="text-center py-5"><div className="spinner-border text-primary" /></div>
      ) : !summary ? (
        <div className="alert alert-warning small">{t("dashboard.none")}</div>
      ) : (
        <>
          {/* Quick Stats */}
          <div className="row g-4 mb-4">
            {stats.map((s) => (
              <div key={s.label} className="col-12 col-sm-6 col-xl-3">
                <div className={`small-box ${s.bg}`}>
                  <div className="sb-value">{s.value}</div>
                  <div className="sb-label">{s.label}</div>
                  <i className={`bi ${s.icon} sb-icon`} />
                  <Link href={s.href} className="sb-foot">View <i className="bi bi-arrow-right-circle ms-1" /></Link>
                </div>
              </div>
            ))}
          </div>

          {/* Action Alerts */}
          {summary.actions.length > 0 && (
            <div className="row mb-4">
              <div className="col-12">
                <div className="card h-100 border-start border-4 border-warning shadow-sm">
                  <div className="card-body">
                    <h2 className="h6 text-uppercase text-secondary mb-3 fw-bold">
                      <i className="bi bi-bell me-2" />{t("actions.title")}
                    </h2>
                    <div className="d-flex flex-column gap-2">
                      {summary.actions.map((a) => (
                        <Link key={a.key} href={a.href}
                          className={`d-flex align-items-center justify-content-between rounded p-3 text-decoration-none border ${actionBg[a.level] || "bg-light text-dark"}`}>
                          <span className="fw-medium">
                            <span className="badge bg-white text-dark border me-2">{a.count}</span>
                            {a.label}
                          </span>
                          <i className="bi bi-arrow-right-circle fs-5" />
                        </Link>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Thematic Tabs */}
          <ul className="nav nav-pills mb-4 gap-2">
            {tabs.map(tab => (
              <li key={tab.id} className="nav-item">
                <button
                  className={`nav-link rounded-pill d-flex align-items-center gap-2 ${activeTab === tab.id ? "active bg-primary text-white" : "bg-white text-dark border"}`}
                  onClick={() => setActiveTab(tab.id)}
                >
                  <i className={`bi ${tab.icon}`} />
                  {tab.label}
                </button>
              </li>
            ))}
            {[
              { href: "/dashboard/programmes", label: t("nav.programmes"), icon: "bi-collection" },
              { href: "/dashboard/sectors", label: t("nav.sectors"), icon: "bi-pie-chart" },
              { href: "/dashboard/inclusion", label: t("nav.inclusion"), icon: "bi-people-fill" },
            ].map((d) => (
              <li key={d.href} className="nav-item">
                <Link
                  href={d.href}
                  className="nav-link rounded-pill d-flex align-items-center gap-2 bg-white text-dark border"
                >
                  <i className={`bi ${d.icon}`} />
                  {d.label}
                </Link>
              </li>
            ))}
          </ul>

          {/* Overview Tab */}
          {activeTab === "overview" && (
            <div className="row g-4 mb-4">
              {/* Budget Card */}
              <div className="col-12 col-xl-4">
                <div className="card h-100 border-0 shadow-sm">
                  <div className="card-body">
                    <h2 className="h6 text-secondary text-uppercase mb-3 fw-bold">{t("dashboard.budget.title")}</h2>
                    <div className="d-flex justify-content-between mb-2">
                      <span className="fw-semibold fs-5 text-primary">{rate}% Executed</span>
                    </div>
                    <div className="progress mb-4" style={{ height: 12, borderRadius: "1rem" }}>
                      <div className={`progress-bar ${rate >= 90 ? "bg-danger" : rate >= 60 ? "bg-warning" : "bg-success"}`}
                        style={{ width: `${Math.min(rate, 100)}%` }} />
                    </div>
                    <div style={{ width: "100%", height: 220 }}>
                      <ResponsiveContainer>
                        <BarChart data={budgetData} margin={{ top: 10, right: 0, left: 0, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e5e7eb" />
                          <XAxis dataKey="name" hide />
                          <YAxis tickFormatter={(v) => `$${v / 1000}k`} width={60} stroke="#9ca3af" fontSize={12} />
                          <RechartsTooltip formatter={(val) => `$${money(Number(val))}`} />
                          <Bar dataKey="Spent" stackId="a" fill="#10b981" radius={[0, 0, 4, 4]} />
                          <Bar dataKey="Remaining" stackId="a" fill="#e5e7eb" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                    <div className="d-flex justify-content-between small text-secondary mt-3">
                      <span>{t("dashboard.budget.spent")}: ${money(summary.budget.spent)}</span>
                      <span>{t("dashboard.budget.allocated")}: ${money(summary.budget.allocated)}</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Goals by Framework */}
              <div className="col-12 col-xl-4">
                <div className="card h-100 border-0 shadow-sm">
                  <div className="card-body">
                    <h2 className="h6 text-secondary text-uppercase mb-3 fw-bold">{t("dashboard.goalsByFramework")}</h2>
                    <div style={{ width: "100%", height: 220 }}>
                      <ResponsiveContainer>
                        <PieChart>
                          <Pie data={summary.goals_by_framework} dataKey="count" nameKey="label"
                            cx="50%" cy="50%" innerRadius={55} outerRadius={85} paddingAngle={3}>
                            {summary.goals_by_framework.map((_, index) => (
                              <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                            ))}
                          </Pie>
                          <RechartsTooltip content={<CustomTooltip />} />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>
                    <ul className="list-unstyled mb-0 mt-2">
                      {summary.goals_by_framework.map((g, i) => (
                        <li key={g.framework} className="d-flex justify-content-between border-bottom py-2 small">
                          <span className="text-truncate me-2 fw-medium">
                            <span className="d-inline-block rounded-circle me-2" style={{ width: 8, height: 8, backgroundColor: COLORS[i % COLORS.length] }} />
                            {g.label}
                          </span>
                          <span className="fw-bold">{g.count}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>

              {/* Proposals by State */}
              <div className="col-12 col-xl-4">
                <div className="card h-100 border-0 shadow-sm">
                  <div className="card-body">
                    <h2 className="h6 text-secondary text-uppercase mb-3 fw-bold">{t("dashboard.proposalsByState")}</h2>
                    <div style={{ width: "100%", height: 220 }}>
                      <ResponsiveContainer>
                        <BarChart data={summary.proposals_by_state} layout="vertical" margin={{ top: 0, right: 20, left: -20, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e5e7eb" />
                          <XAxis type="number" hide />
                          <YAxis type="category" dataKey="label" width={120} stroke="#9ca3af" fontSize={11} tickLine={false} axisLine={false} />
                          <RechartsTooltip content={<CustomTooltip />} />
                          <Bar dataKey="count" fill="#3b82f6" radius={[0, 4, 4, 0]} barSize={20}>
                            {summary.proposals_by_state.map((_, index) => (
                              <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === "sdp" && <SdpTab />}
          {activeTab === "sdg" && <SdgTab />}
        </>
      )}
    </div>
  );
}
