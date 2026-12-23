"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import ExportButtons from "@/components/export/ExportButtons";
import { YearSelect } from "@/components/YearSelect";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { pct } from "@/lib/programmes";
import { money } from "@/lib/projects";
import { workflowName } from "@/lib/proposalText";
import { useYear, withYear } from "@/lib/year";

interface Summary {
  counts: { strategic_goals: number; indicators: number; proposals: number; allocations: number };
  goals_by_framework: { framework: string; count: number }[];
  proposals_by_state: { state: string; label: string; count: number }[];
  budget: { allocated: string; committed: string; spent: string; execution_rate: number | null };
  actions: { key: string; label: string; count: number; href: string }[];
}
interface Goal {
  id: number;
  code: string;
  title: string;
  status: string;
  target_year: number | null;
  ministry: string | null;
  indicator_count: number;
  with_data: number;
  achievement: number | null;
}

const FRAMEWORKS = ["sdp", "mtp", "sdg", "asean"];
const STATUS_BADGE: Record<string, string> = {
  on_track: "badge-soft-success",
  completed: "badge-soft-success",
  at_risk: "badge-soft-warning",
  delayed: "badge-soft-danger",
};

/** Labelled bars; each length is a share of the largest count. */
function Bars({ rows }: { rows: { key: string; label: string; count: number }[] }) {
  const { t } = useI18n();
  const max = Math.max(1, ...rows.map((r) => r.count));
  if (!rows.length) return <p className="text-secondary mb-0">{t("c.noData")}</p>;
  return (
    <ul className="list-unstyled mb-0">
      {rows.map((r) => (
        <li key={r.key} className="mb-3">
          <div className="d-flex justify-content-between small mb-1">
            <span>{r.label}</span>
            <strong>{r.count}</strong>
          </div>
          <div className="progress" style={{ height: 6 }} aria-hidden>
            <div className="progress-bar" style={{ width: `${(r.count / max) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

function FrameworkTab({ framework, year }: { framework: string; year: number | null }) {
  const { t } = useI18n();
  const [goals, setGoals] = useState<Goal[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let current = true;
    setGoals(null);
    setFailed(false);
    apiFetch<{ goals: Goal[] }>(withYear(`/api/dashboard/goals/?framework=${framework}`, year))
      .then((d) => current && setGoals(d.goals))
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
    };
  }, [framework, year]);

  if (failed) return <div className="alert alert-danger" role="alert">{t("c.loadFailed")}</div>;
  if (!goals) return <p className="text-secondary">{t("c.loading")}</p>;
  const indicators = goals.reduce((sum, g) => sum + g.indicator_count, 0);
  const withData = goals.reduce((sum, g) => sum + g.with_data, 0);

  return (
    <div className="card mb-4">
      <div className="card-body">
        <h2 className="h5 mb-1">{t(`framework.${framework}`)}</h2>
        <p className="text-secondary mb-0">
          {t("{goals} goals. {withData} of {indicators} indicators have data.", {
            goals: goals.length,
            withData,
            indicators,
          })}
        </p>
      </div>
      {goals.length > 0 && (
        <div className="table-responsive" tabIndex={0} role="region" aria-label={t(`framework.${framework}`)}>
          <table className="table align-middle mb-0">
            <thead>
              <tr>
                <th>{t("c.goal")}</th>
                <th>{t("c.ministry")}</th>
                <th>{t("c.targetYear")}</th>
                <th>{t(year ? "Current status" : "c.status")}</th>
                <th>{t("Indicators with data")}</th>
                <th>{t("Average achievement")}</th>
              </tr>
            </thead>
            <tbody>
              {goals.map((g) => (
                <tr key={g.id}>
                  <td>
                    <Link href={`/planning/goals/${g.id}`}>
                      {g.code && <strong>{g.code} </strong>}
                      {g.title}
                    </Link>
                  </td>
                  <td>{g.ministry ?? "—"}</td>
                  <td>{g.target_year ?? "—"}</td>
                  <td>
                    <span className={`badge ${STATUS_BADGE[g.status] ?? "badge-soft-secondary"}`}>
                      {t(`status.${g.status}`)}
                    </span>
                  </td>
                  <td>{t("c.of", { a: g.with_data, b: g.indicator_count })}</td>
                  <td>{pct(g.achievement)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const { t, locale } = useI18n();
  const pageRef = useRef<HTMLDivElement>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [failed, setFailed] = useState(false);
  const [tab, setTab] = useState("summary");
  const [year, setYear] = useYear();

  useEffect(() => {
    let current = true;
    setFailed(false);
    apiFetch<Summary>(withYear("/api/dashboard/summary/", year))
      .then((d) => current && setSummary(d))
      .catch(() => {
        if (!current) return;
        setSummary(null);
        setFailed(true);
      });
    return () => {
      current = false;
    };
  }, [year]);

  if (!user) return null;

  // Has no history: say so beside figures of a chosen year.
  const now = (label: string) => (year ? `${t(label)} (${t("today")})` : t(label));
  const tiles: [label: string, value: number, href: string, icon: string][] = summary
    ? [
        [now("Strategic goals"), summary.counts.strategic_goals, "/planning/strategy", "bi-bullseye"],
        [now("c.indicators"), summary.counts.indicators, "/planning/indicators", "bi-graph-up"],
        [t("Proposals"), summary.counts.proposals, "/appraisal/proposals", "bi-file-earmark-text"],
        [t("Budget allocations"), summary.counts.allocations, "/budget", "bi-cash-coin"],
      ]
    : [];
  const noBudget = Boolean(year) && summary?.counts.allocations === 0;
  const rate = summary?.budget.execution_rate ?? 0;

  const partner = user.role_codes.includes("donor_viewer") && !user.ministry;
  const title = t(user.has_national_scope ? "National overview" : partner ? "Funded portfolio" : "Ministry overview");
  return (
    <div ref={pageRef}>
      <div className="d-flex flex-wrap align-items-start justify-content-between mb-3 gap-2">
        <div>
          <h1 className="h3 mb-1">{title}</h1>
          <p className="text-secondary mb-0">
            {user.has_national_scope ? t("c.allMinistries") : (partner ? user.funding_source_names.join(", ") : user.ministry_name) || "—"}
          </p>
        </div>
        <ExportButtons target={pageRef} title={year ? `${title} ${year}` : title} />
      </div>

      <YearSelect
        year={year}
        onChange={setYear}
        note={t(
          tab === "summary"
            ? "A year shows the proposals first submitted in it (drafts: created) and the budget of that fiscal year. Goals, indicators, statuses and tasks are always today's."
            : "A year shows the results at its end, against the targets of that year. The status of a goal is today's.",
        )}
      />

      <ul className="nav nav-pills gap-1 mb-4">
        {["summary", ...FRAMEWORKS].map((name) => (
          <li key={name} className="nav-item">
            <button
              type="button"
              className={`nav-link ${tab === name ? "active" : ""}`}
              aria-current={tab === name ? "page" : undefined}
              onClick={() => setTab(name)}
            >
              {name === "summary" ? t("Summary") : name === "sdg" ? "SDG" : name.toUpperCase()}
            </button>
          </li>
        ))}
      </ul>

      {failed && <div className="alert alert-danger" role="alert">{t("c.loadFailed")}</div>}
      {!summary && !failed && <p className="text-secondary">{t("c.loading")}</p>}
      {tab !== "summary" && <FrameworkTab framework={tab} year={year} />}

      {tab === "summary" && summary && (
        <>
          <div className="row g-3 mb-4">
            {tiles.map(([label, value, href, icon]) => (
              <div key={href} className="col-6 col-xl-3">
                <Link href={href} className="card h-100 text-decoration-none">
                  <div className="card-body">
                    <div className="text-secondary small">
                      <i className={`bi ${icon} me-2`} aria-hidden />
                      {label}
                    </div>
                    <div className="h2 mb-0 text-body">{value.toLocaleString("en-GB")}</div>
                  </div>
                </Link>
              </div>
            ))}
          </div>

          {summary.actions.length > 0 && (
            <div className="card mb-4">
              <div className="card-body pb-2">
                <h2 className="h5 mb-0">{now("Needs action")}</h2>
              </div>
              <div className="list-group list-group-flush">
                {summary.actions.map((a) => (
                  <Link
                    key={a.key}
                    href={a.href}
                    className="list-group-item list-group-item-action d-flex justify-content-between"
                  >
                    {t(a.label)}
                    <strong>{a.count}</strong>
                  </Link>
                ))}
              </div>
            </div>
          )}

          <div className="row g-3">
            <div className="col-12 col-xl-4">
              <div className="card h-100">
                <div className="card-body">
                  <h2 className="h5 mb-3">{t("Budget execution")}{year ? ` ${year}` : ""}</h2>
                  <div className="h2 mb-2">{pct(summary.budget.execution_rate)}</div>
                  <div
                    className="progress mb-3"
                    role="progressbar"
                    aria-label={t("Budget execution")}
                    aria-valuenow={rate}
                    aria-valuemin={0}
                    aria-valuemax={100}
                  >
                    <div className="progress-bar" style={{ width: `${Math.min(rate, 100)}%` }} />
                  </div>
                  <dl className="row mb-0">
                    <dt className="col-6 fw-normal text-secondary">{t("Allocated")}</dt>
                    <dd className="col-6 text-end">{noBudget ? t("c.noData") : money(summary.budget.allocated)}</dd>
                    <dt className="col-6 fw-normal text-secondary">{t("Committed, not yet paid")}</dt>
                    <dd className="col-6 text-end">{noBudget ? t("c.noData") : money(summary.budget.committed)}</dd>
                    <dt className="col-6 fw-normal text-secondary">{t("c.spent")}</dt>
                    <dd className="col-6 text-end mb-0">{noBudget ? t("c.noData") : money(summary.budget.spent)}</dd>
                  </dl>
                </div>
              </div>
            </div>
            <div className="col-12 col-md-6 col-xl-4">
              <div className="card h-100">
                <div className="card-body">
                  <h2 className="h5 mb-3">{now("Goals by framework")}</h2>
                  <Bars
                    rows={summary.goals_by_framework.map((g) => ({
                      key: g.framework,
                      label: t(`framework.${g.framework}`),
                      count: g.count,
                    }))}
                  />
                </div>
              </div>
            </div>
            <div className="col-12 col-md-6 col-xl-4">
              <div className="card h-100">
                <div className="card-body">
                  <h2 className="h5 mb-3">{t(year ? "Proposals by current status" : "Proposals by status")}</h2>
                  <Bars
                    rows={summary.proposals_by_state.map((p) => ({
                      key: p.state,
                      label: workflowName(locale, "state", p.state, p.label),
                      count: p.count,
                    }))}
                  />
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
