"use client";

import Link from "next/link";
import { Fragment, useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip as RechartsTooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  CartesianGrid,
} from "recharts";

import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

interface Summary {
  counts: {
    strategic_goals: number;
    indicators: number;
    proposals: number;
    allocations: number;
  };
  goals_by_framework: { framework: string; label: string; count: number }[];
  proposals_by_state: { state: string; label: string; count: number }[];
  budget: { allocated: string; spent: string; execution_rate: number | null };
  phases: {
    planning: { goals: number; indicators: number };
    approval: { pending: number };
    allocation: { allocations: number; allocated: string };
    implementation: { available: boolean };
    monitoring: { tracked: number; total: number; execution_rate: number | null };
    evaluation: { reports: number };
  };
  actions: { key: string; label: string; count: number; href: string; level: string }[];
}

function money(value: string | number): string {
  return Number(value).toLocaleString();
}

const COLORS = ["#ce1126", "#fecb00", "#10b981", "#3b82f6", "#8b5cf6", "#64748b"];

export default function DashboardPage() {
  const { user } = useAuth();
  const { t } = useI18n();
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

  const stats = summary
    ? [
        {
          label: t("dashboard.stats.goals"),
          value: summary.counts.strategic_goals,
          bg: "bg-primary",
          icon: "bi-diagram-3",
          href: "/dashboard/planning",
        },
        {
          label: t("dashboard.stats.indicators"),
          value: summary.counts.indicators,
          bg: "bg-success",
          icon: "bi-graph-up",
          href: "/dashboard/indicators",
        },
        {
          label: t("dashboard.stats.proposals"),
          value: summary.counts.proposals,
          bg: "bg-warning",
          icon: "bi-file-earmark-text",
          href: "/dashboard/proposals",
        },
        {
          label: t("dashboard.stats.allocations"),
          value: summary.counts.allocations,
          bg: "bg-info",
          icon: "bi-cash-coin",
          href: "/dashboard/budget",
        },
      ]
    : [];

  const rate = summary?.budget.execution_rate ?? 0;
  const budgetData = [
    {
      name: "Budget",
      Spent: Number(summary?.budget.spent || 0),
      Remaining: Number(summary?.budget.allocated || 0) - Number(summary?.budget.spent || 0),
    },
  ];

  const actionBg: Record<string, string> = {
    info: "bg-info-subtle text-info-emphasis",
    warning: "bg-warning-subtle text-warning-emphasis",
    danger: "bg-danger-subtle text-danger-emphasis",
  };

  return (
    <div>
      <div className="d-flex flex-wrap align-items-center justify-content-between mb-4 gap-2">
        <h1 className="h3 fw-semibold mb-0">
          {t("dashboard.welcome")}, {user.full_name || user.email}
        </h1>
        <div className="d-flex flex-wrap gap-2">
          <span className="badge bg-white text-dark border p-2">
            {t("dashboard.ministry")}: {user.ministry_name ?? "—"}
          </span>
          <span className="badge bg-white text-dark border p-2">
            {t("dashboard.scope")}:{" "}
            {user.has_national_scope
              ? t("dashboard.scope.national")
              : t("dashboard.scope.ministry")}
          </span>
        </div>
      </div>

      {loading ? (
        <div className="text-secondary small">{t("common.loading")}</div>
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
                  <Link href={s.href} className="sb-foot">
                    View <i className="bi bi-arrow-right-circle ms-1" />
                  </Link>
                </div>
              </div>
            ))}
          </div>

          {/* Action Alerts */}
          {summary.actions.length > 0 && (
            <div className="row mb-4">
              <div className="col-12">
                <div className="card h-100 border-start border-4 border-warning">
                  <div className="card-body">
                    <h2 className="h6 text-uppercase text-secondary mb-3 fw-bold">
                      <i className="bi bi-bell me-2" />
                      {t("actions.title")}
                    </h2>
                    <div className="d-flex flex-column gap-2">
                      {summary.actions.map((a) => (
                        <Link
                          key={a.key}
                          href={a.href}
                          className={`d-flex align-items-center justify-content-between rounded p-3 text-decoration-none border ${
                            actionBg[a.level] || "bg-light text-dark"
                          }`}
                        >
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
            <li className="nav-item">
              <button
                className={`nav-link rounded-pill ${activeTab === "overview" ? "active bg-primary text-white" : "bg-white text-dark border"}`}
                onClick={() => setActiveTab("overview")}
              >
                National Overview
              </button>
            </li>
            <li className="nav-item">
              <button
                className={`nav-link rounded-pill ${activeTab === "sdp" ? "active bg-primary text-white" : "bg-white text-dark border"}`}
                onClick={() => setActiveTab("sdp")}
              >
                SDP 2011–2030
              </button>
            </li>
            <li className="nav-item">
              <button
                className={`nav-link rounded-pill ${activeTab === "sdg" ? "active bg-primary text-white" : "bg-white text-dark border"}`}
                onClick={() => setActiveTab("sdg")}
              >
                SDG Goals
              </button>
            </li>
          </ul>

          {/* Tab Content */}
          {activeTab === "overview" && (
            <div className="row g-4 mb-4">
              <div className="col-12 col-xl-4">
                <div className="card h-100">
                  <div className="card-body">
                    <h2 className="h6 text-secondary text-uppercase mb-3 fw-bold">
                      {t("dashboard.budget.title")}
                    </h2>
                    <div className="d-flex justify-content-between mb-2">
                      <span className="fw-semibold fs-5 text-primary">
                        {rate}% Executed
                      </span>
                    </div>
                    <div className="progress mb-4" style={{ height: 12, borderRadius: "1rem" }}>
                      <div
                        className={`progress-bar ${rate >= 90 ? "bg-danger" : rate >= 60 ? "bg-warning" : "bg-success"}`}
                        style={{ width: `${Math.min(rate, 100)}%` }}
                      />
                    </div>
                    
                    <div style={{ width: "100%", height: 250 }}>
                      <ResponsiveContainer>
                        <BarChart data={budgetData} margin={{ top: 20, right: 0, left: 0, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e5e7eb" />
                          <XAxis dataKey="name" hide />
                          <YAxis tickFormatter={(val) => `$${val/1000}k`} width={60} stroke="#9ca3af" fontSize={12} />
                          <RechartsTooltip formatter={(val: number) => `$${money(val)}`} />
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

              <div className="col-12 col-xl-4">
                <div className="card h-100">
                  <div className="card-body">
                    <h2 className="h6 text-secondary text-uppercase mb-3 fw-bold">
                      {t("dashboard.goalsByFramework")}
                    </h2>
                    <div style={{ width: "100%", height: 250 }}>
                      <ResponsiveContainer>
                        <PieChart>
                          <Pie
                            data={summary.goals_by_framework}
                            dataKey="count"
                            nameKey="label"
                            cx="50%"
                            cy="50%"
                            innerRadius={60}
                            outerRadius={90}
                            paddingAngle={2}
                          >
                            {summary.goals_by_framework.map((entry, index) => (
                              <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                            ))}
                          </Pie>
                          <RechartsTooltip />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>
                    <ul className="list-unstyled mb-0 mt-3">
                      {summary.goals_by_framework.map((g, i) => (
                        <li key={g.framework} className="d-flex justify-content-between border-bottom py-2 small">
                          <span className="text-truncate me-2 fw-medium">
                            <span className="d-inline-block rounded-circle me-2" style={{ width: 8, height: 8, backgroundColor: COLORS[i % COLORS.length] }}></span>
                            {g.label}
                          </span>
                          <span className="fw-bold">{g.count}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>

              <div className="col-12 col-xl-4">
                <div className="card h-100">
                  <div className="card-body">
                    <h2 className="h6 text-secondary text-uppercase mb-3 fw-bold">
                      {t("dashboard.proposalsByState")}
                    </h2>
                    <div style={{ width: "100%", height: 250 }}>
                      <ResponsiveContainer>
                        <BarChart data={summary.proposals_by_state} layout="vertical" margin={{ top: 0, right: 20, left: -20, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e5e7eb" />
                          <XAxis type="number" hide />
                          <YAxis type="category" dataKey="label" width={120} stroke="#9ca3af" fontSize={11} tickLine={false} axisLine={false} />
                          <RechartsTooltip />
                          <Bar dataKey="count" fill="#3b82f6" radius={[0, 4, 4, 0]} barSize={20}>
                            {summary.proposals_by_state.map((entry, index) => (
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

          {activeTab === "sdp" && (
            <div className="card mb-4">
              <div className="card-body text-center py-5">
                <i className="bi bi-bar-chart-steps text-secondary opacity-50 mb-3" style={{ fontSize: "4rem" }} />
                <h3 className="h5 mt-3 fw-bold">SDP 2011–2030 Dashboard</h3>
                <p className="text-muted">Specific strategic indicators and targets for the National Development Plan will be mapped here.</p>
              </div>
            </div>
          )}

          {activeTab === "sdg" && (
            <div className="card mb-4">
              <div className="card-body text-center py-5">
                <i className="bi bi-globe text-secondary opacity-50 mb-3" style={{ fontSize: "4rem" }} />
                <h3 className="h5 mt-3 fw-bold">Sustainable Development Goals</h3>
                <p className="text-muted">SDG-specific indicator performance against international benchmarks will be mapped here.</p>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
