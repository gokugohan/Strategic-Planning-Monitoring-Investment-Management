"use client";

/*
 * Investment project registry (Spec §8.9): approved proposals under
 * implementation, with stage, physical and financial progress and schedule status.
 */

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { ProgressBar, ScheduleBadge, StageStepper } from "@/components/projects/ProjectBits";
import { PublishWaiting } from "@/components/projects/PublishWaiting";
import { SortTh, useSorted } from "@/components/SortTh";
import { YearSelect } from "@/components/YearSelect";
import { apiFetch, type Paginated } from "@/lib/api";
import { SCHEDULE_META, STAGES, day, hasBudget, money, type Project, type ScheduleStatus } from "@/lib/projects";
import { useI18n } from "@/lib/i18n";
import { useYear, withYear } from "@/lib/year";
import { recordPath } from "@/lib/recordPath";

const STATUS_ORDER: ScheduleStatus[] = ["delayed", "at_risk", "on_track", "not_started", "not_reported", "completed"];

export default function ProjectsPage() {
  const { t } = useI18n();
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [status, setStatus] = useState<ScheduleStatus | "">("");
  const [search, setSearch] = useState("");
  const [year, setYear] = useYear();

  useEffect(() => {
    let current = true;
    setLoading(true);
    setError("");
    apiFetch<Paginated<Project>>(withYear("/api/projects/?page_size=1000", year))
      .then((d) => current && setProjects(d.results))
      .catch(() => current && setError(t("Failed to load projects.")))
      .finally(() => current && setLoading(false));
    return () => {
      current = false;
    };
  }, [year, attempt]);

  const counts = useMemo(() => {
    const c = Object.fromEntries(STATUS_ORDER.map((s) => [s, 0])) as Record<ScheduleStatus, number>;
    projects.forEach((p) => (c[p.schedule.status] += 1));
    return c;
  }, [projects]);

  const shown = useMemo(() => {
    const q = search.trim().toLowerCase();
    return projects
      .filter((p) => !status || p.schedule.status === status)
      .filter((p) => !q || `${p.code} ${p.title} ${p.ministry_name}`.toLowerCase().includes(q))
      .sort(
        (a, b) =>
          STATUS_ORDER.indexOf(a.schedule.status) - STATUS_ORDER.indexOf(b.schedule.status) ||
          b.schedule.days_late - a.schedule.days_late ||
          a.code.localeCompare(b.code),
      );
  }, [projects, status, search]);

  const { sorted, sort, setSort } = useSorted(shown, {
    title: (p) => p.title,
    stage: (p) => STAGES.findIndex((s) => s.code === p.stage),
    progress: (p) => p.physical_progress,
    schedule: (p) => STATUS_ORDER.indexOf(p.schedule.status),
    milestone: (p) => p.next_milestone?.due_date,
    spent: (p) => Number(p.spent),
  });
  const known = !loading && !error; // zero is a number; "not loaded" is not

  const totals = useMemo(
    () => ({
      allocated: projects.reduce((s, p) => s + Number(p.allocated), 0),
      spent: projects.reduce((s, p) => s + Number(p.spent), 0),
    }),
    [projects],
  );

  // Has no history: say so beside the money of a chosen year.
  const now = (label: string) => (year ? `${t(label)} (${t("today")})` : t(label));
  return (
    <div>
      <div className="d-flex flex-wrap justify-content-between align-items-end gap-2 mb-3">
        <div>
          <h1 className="h4 mb-1">{t("Investment projects")}</h1>
          <p className="text-secondary small mb-0">
            {t("Approved proposals under implementation. Stage and physical progress come from field reports; spending from recorded expenditures.")}
          </p>
        </div>
        <PublishWaiting onPublished={() => setAttempt((n) => n + 1)} />
      </div>

      <YearSelect
        year={year}
        onChange={setYear}
        note={t("A year shows the projects active at any time in it, and the money of that fiscal year. Stage, physical progress and schedule are always today's. Projects without dates are always listed and marked.")}
      />

      <div className="row g-2 mb-3">
        {STATUS_ORDER.map((s) => {
          const meta = SCHEDULE_META[s];
          const active = status === s;
          return (
            <div key={s} className="col-6 col-md">
              <button
                type="button"
                className={`card w-100 text-start h-100 ${active ? `border-${meta.tone}` : ""}`}
                aria-pressed={active}
                onClick={() => setStatus(active ? "" : s)}
              >
                <span className="card-body py-2 px-3 d-block">
                  <span className="d-block small text-secondary">
                    <i className={`bi ${meta.icon} text-${meta.tone} me-1`} aria-hidden="true" />
                    {t(meta.label)}
                  </span>
                  <span className="h4 mb-0 d-block">{known ? counts[s] : "–"}</span>
                </span>
              </button>
            </div>
          );
        })}
        <div className="col-12 col-md">
          <div className="card h-100">
            <div className="card-body py-2 px-3">
              <span className="d-block small text-secondary">{t("Spent of allocated")}{year ? ` ${year}` : ""}</span>
              <span className="h5 mb-0 d-block">
                {known ? (
                  <>
                    {money(totals.spent)} <span className="text-secondary small">/ {money(totals.allocated)}</span>
                  </>
                ) : (
                  "–"
                )}
              </span>
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header bg-transparent d-flex flex-wrap gap-2 align-items-center">
          <label className="visually-hidden" htmlFor="project-search">
            {t("Search projects")}
          </label>
          <input
            id="project-search"
            className="form-control form-control-sm"
            style={{ maxWidth: 280 }}
            placeholder={t("Search code, title or ministry")}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          {status && (
            <button type="button" className="btn btn-sm btn-link" onClick={() => setStatus("")}>
              {t("Clear filter:")} {t(SCHEDULE_META[status].label)}
            </button>
          )}
        </div>

        {loading ? (
          <div className="card-body text-secondary small">{t("Loading…")}</div>
        ) : error ? (
          <div className="card-body">
            <LoadFailed className="mb-0" text={error} onRetry={() => setAttempt(attempt + 1)} />
          </div>
        ) : shown.length === 0 ? (
          <div className="card-body text-secondary small">
            {projects.length === 0 && year
              ? t("No project was active in {year}.", { year })
              : projects.length === 0
              ? t("No approved projects yet. A proposal appears here once it is approved.")
              : t("No projects match the filter.")}
          </div>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle mb-0">
              <thead>
                <tr>
                  <SortTh by="title" sort={sort} onSort={setSort}>{t("Project")}</SortTh>
                  <SortTh by="stage" sort={sort} onSort={setSort}>{now("Stage")}</SortTh>
                  <SortTh by="progress" sort={sort} onSort={setSort} style={{ minWidth: 200 }}>
                    {now("Progress")}
                  </SortTh>
                  <SortTh by="schedule" sort={sort} onSort={setSort}>{now("Schedule")}</SortTh>
                  <SortTh by="milestone" sort={sort} onSort={setSort}>{now("Next milestone")}</SortTh>
                  <SortTh by="spent" sort={sort} onSort={setSort} className="text-end">
                    {t("Spent / allocated")}{year ? ` ${year}` : ""}
                  </SortTh>
                </tr>
              </thead>
              <tbody>
                {sorted.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <Link href={recordPath("/implementation/projects", p.id, p.title)} className="fw-medium">
                        {p.title}
                      </Link>
                      <span className="d-block small text-secondary">
                        {p.code} · {p.ministry_name}
                        {p.municipality_name ? ` · ${p.municipality_name}` : ""}
                      </span>
                      {year && p.lacks_dates && (
                        <span className="badge badge-soft-warning me-1">{t("Dates missing")}</span>
                      )}
                      {p.publication && (
                        <span className={`badge ${p.publication === "published" ? "badge-soft-success" : "badge-soft-secondary"}`}>
                          {t(p.publication === "published" ? "Published" : "Waiting to be published")}
                        </span>
                      )}
                    </td>
                    <td className="text-nowrap">
                      <StageStepper stage={p.stage} compact />
                    </td>
                    <td>
                      <ProgressBar
                        label={t("Physical")}
                        value={p.physical_progress}
                        marker={p.schedule.expected_progress}
                        markerLabel={t("Expected by now: {expected_progress}%", { expected_progress: p.schedule.expected_progress })}
                      />
                      <ProgressBar label={`${t("Financial")}${year ? ` ${year}` : ""}`} value={hasBudget(p) ? p.financial_progress : null} />
                    </td>
                    <td>
                      <ScheduleBadge schedule={p.schedule} />
                      {p.schedule.overdue_milestones > 0 && (
                        <span className="d-block small text-secondary mt-1">
                          {t("Overdue milestones: {n}", { n: p.schedule.overdue_milestones })}
                        </span>
                      )}
                    </td>
                    <td className="small">
                      {p.next_milestone ? (
                        <>
                          {p.next_milestone.title}
                          <span className="d-block text-secondary">{day(p.next_milestone.due_date)}</span>
                        </>
                      ) : (
                        <span className="text-secondary">—</span>
                      )}
                    </td>
                    <td className="text-end text-nowrap small">
                      {hasBudget(p) ? (
                        <>
                          {money(p.spent)}
                          <span className="d-block text-secondary">{t("of")} {money(p.allocated)}</span>
                        </>
                      ) : (
                        <span className="text-secondary">{t("No budget line")}</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
