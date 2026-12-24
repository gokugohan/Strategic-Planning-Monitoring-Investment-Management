"use client";

/*
 * One investment project (Spec §8.9): stage, physical vs planned progress,
 * spending, schedule, milestones, field reports and evidence.
 */

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { LoadFailed } from "@/components/LoadFailed";
import { LocationCard } from "@/components/projects/LocationCard";
import { PublicationCard } from "@/components/projects/PublicationCard";
import { ProgressBar, ScheduleBadge, StageStepper } from "@/components/projects/ProjectBits";
import { ApiError, apiFetch, apiUpload, type Paginated } from "@/lib/api";
import { usePageName } from "@/lib/pageName";
import { useCan, type Scope } from "@/lib/permissions";
import {
  STAGES,
  day,
  hasBudget,
  money,
  todayIso,
  type Milestone,
  type ProgressReport,
  type Project,
} from "@/lib/projects";
import { useAsk } from "@/lib/ask";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";
import { recordPath, useRecordAddress, useRecordId } from "@/lib/recordPath";

interface Doc {
  id: number;
  title: string;
  category_display: string;
  latest_filename: string | null;
  download_url: string;
  created_at: string;
}

function mayAct(scope: Scope, ministry: number | undefined, own: number | null) {
  return scope === "national" || (scope === "ministry" && ministry === own);
}

const ms = (iso: string) => new Date(`${iso}T00:00:00`).getTime();

export default function ProjectDetailPage() {
  const { t } = useI18n();
  const id = useRecordId();
  const { scope, ownMinistry, asPartner } = useCan();

  const [project, setProject] = useState<Project | null>(null);
  const [milestones, setMilestones] = useState<Milestone[]>([]);
  const [reports, setReports] = useState<ProgressReport[]>([]);
  const [docs, setDocs] = useState<Doc[]>([]);
  const [loadError, setLoadError] = useState("");
  const [missing, setMissing] = useState(false);
  usePageName(project?.code);
  useRecordAddress("/implementation/projects", project);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    const [p, m, r, d] = await Promise.all([
      apiFetch<Project>(`/api/projects/${id}/`),
      apiFetch<Paginated<Milestone>>(`/api/project-milestones/?project=${id}&page_size=1000&ordering=due_date`),
      apiFetch<Paginated<ProgressReport>>(`/api/progress-reports/?project=${id}&page_size=1000`),
      apiFetch<Paginated<Doc>>(
        `/api/documents/?entity_type=proposals.projectproposal&entity_id=${id}&page_size=1000`,
      ),
    ]);
    setProject(p);
    setMilestones(m.results);
    setReports(r.results);
    setDocs(d.results);
  }, [id]);

  useEffect(() => {
    load()
      .catch((err) => {
        const gone = err instanceof ApiError && err.status === 404;
        setMissing(gone);
        setLoadError(
          gone
            ? t("This project does not exist, is not approved yet, or is outside your ministry.")
            : t("Failed to load the project."),
        );
      })
      .finally(() => setLoading(false));
  }, [load]);

  const can = (action: "create" | "edit" | "delete") =>
    mayAct(scope("project_monitoring", action), project?.ministry, ownMinistry);
  const canUpload = mayAct(scope("document", "create"), project?.ministry, ownMinistry);

  // --- chart: actual physical progress vs a straight-line plan ---------------
  const chart = useMemo(() => {
    if (!project) return null;
    const actual = [...reports]
      .sort((a, b) => a.report_date.localeCompare(b.report_date))
      .map((r) => ({ t: ms(r.report_date), actual: r.physical_progress, label: day(r.report_date) }));
    const plan =
      project.planned_start && project.planned_end
        ? [
            { t: ms(project.planned_start), planned: 0, label: t("Planned start {a}", { a: day(project.planned_start) }) },
            { t: ms(project.planned_end), planned: 100, label: t("Planned end {a}", { a: day(project.planned_end) }) },
          ]
        : [];
    if (actual.length === 0 && plan.length === 0) return null;
    const data = [...plan, ...actual].sort((a, b) => a.t - b.t);
    const times = data.map((d) => d.t).concat(Date.now());
    return { data, min: Math.min(...times), max: Math.max(...times), hasPlan: plan.length > 0 };
  }, [project, reports]);

  if (loading) return <div className="text-secondary">{t("Loading…")}</div>;
  if (loadError || !project)
    return (
      <div>
        <Link href="/implementation/projects" className="small">
          {t("← Projects")}
        </Link>
        {missing ? (
          <div className="alert alert-warning mt-3" role="alert">{loadError}</div>
        ) : (
          <LoadFailed className="mt-3" text={loadError} />
        )}
      </div>
    );

  const s = project.schedule;
  const refresh = async (message: string) => {
    await load();
    setNotice(message);
  };

  return (
    <div>
      <Link href="/implementation/projects" className="small">
        {t("← Projects")}
      </Link>

      <div className="d-flex flex-wrap justify-content-between align-items-start gap-2 mt-2 mb-3">
        <div>
          <h1 className="h4 mb-1">{project.title}</h1>
          <div className="text-secondary small">
            {project.code} · {project.ministry_name}
            {project.municipality_name ? ` · ${project.municipality_name}` : ""}
            {project.program_title ? ` · ${project.program_title}` : ""}
          </div>
        </div>
        <div className="d-flex gap-2 align-items-center">
          <ScheduleBadge schedule={s} />
          <Link href={recordPath("/appraisal/proposals", project.id, project.title)} className="btn btn-sm btn-outline-secondary">
            {t("Proposal")}
          </Link>
        </div>
      </div>

      <div className="card mb-3">
        <div className="card-body py-2">
          <h2 className="h6 mb-1">{t("Implementation stage")}</h2>
          <p className="small text-secondary mb-2">
            {t(
              project.stage
                ? "The highlighted step is where the project is now, from its latest progress report."
                : "The steps a project goes through. None is highlighted, because there is no progress report yet.",
            )}
          </p>
          <StageStepper stage={project.stage} />
        </div>
      </div>

      {notice && (
        <div className="alert alert-success py-2 small" role="status">
          {notice}
        </div>
      )}

      {project.description && (
        <div className="card mb-3">
          <div className="card-body">
            <h2 className="h6">{t("c.description")}</h2>
            <p className="small mb-0 text-break" style={{ whiteSpace: "pre-line" }}>{project.description}</p>
          </div>
        </div>
      )}

      <div className="row g-3 mb-3">
        <div className="col-md-4">
          <div className="card h-100">
            <div className="card-body">
              <h2 className="h6">{t("Progress")}</h2>
              <ProgressBar
                label={t("Physical (latest report)")}
                value={project.physical_progress}
                marker={s.expected_progress}
                markerLabel={t("Expected by now: {expected_progress}%", { expected_progress: s.expected_progress })}
              />
              {s.expected_progress !== null && (
                <p className="small text-secondary mb-2">
                  {t("The mark shows where an even pace would be today: {n}%.", { n: s.expected_progress })}
                </p>
              )}
              <ProgressBar label={t("Financial (spent of allocated)")} value={hasBudget(project) ? project.financial_progress : null} />
            </div>
          </div>
        </div>
        <div className="col-md-4">
          <div className="card h-100">
            <div className="card-body">
              <h2 className="h6">{t("Cost")}</h2>
              <dl className="row small mb-0">
                <dt className="col-6 fw-normal text-secondary">{t("Estimated")}</dt>
                <dd className="col-6 text-end">{money(project.estimated_cost)}</dd>
                <dt className="col-6 fw-normal text-secondary">{t("Allocated")}</dt>
                <dd className="col-6 text-end">{hasBudget(project) ? money(project.allocated) : t("No budget line")}</dd>
                <dt className="col-6 fw-normal text-secondary">{t("Committed, not yet paid")}</dt>
                <dd className="col-6 text-end">{hasBudget(project) ? money(project.committed) : "—"}</dd>
                <dt className="col-6 fw-normal text-secondary">{t("Spent (actual cost)")}</dt>
                <dd className="col-6 text-end fw-semibold">{hasBudget(project) ? money(project.spent) : "—"}</dd>
              </dl>
              <p className="small text-secondary mb-0 mt-2">
                {t("From budget allocations linked to this project and the expenditures recorded against them.")}
              </p>
            </div>
          </div>
        </div>
        <div className="col-md-4">
          <DatesCard project={project} canEdit={can("edit")} onSaved={refresh} />
        </div>
      </div>

      <div className="card mb-3">
        <div className="card-body">
          <h2 className="h6 mb-1">{t("Physical progress against plan")}</h2>
          {!chart ? (
            <div className="text-secondary small">{t("Add planned dates or a progress report to see the trend.")}</div>
          ) : (
            <>
              <ul className="list-inline small text-secondary mb-2" aria-hidden="true">
                <li className="list-inline-item me-3">
                  <svg width="22" height="8" className="me-1"><line x1="0" y1="4" x2="22" y2="4" stroke="var(--bs-primary)" strokeWidth="2" /></svg>
                  {t("Actual (field reports)")}
                </li>
                {chart.hasPlan && (
                  <li className="list-inline-item">
                    <svg width="22" height="8" className="me-1"><line x1="0" y1="4" x2="22" y2="4" stroke="var(--bs-secondary-color)" strokeWidth="2" strokeDasharray="5 3" /></svg>
                    {t("Planned (straight line, start to end)")}
                  </li>
                )}
              </ul>
              <figure className="mb-0" aria-label={t("Physical progress over time; the reports are listed below.")}>
                <ResponsiveContainer width="100%" height={240}>
                  <LineChart data={chart.data} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke="var(--bs-border-color-translucent)" />
                    <XAxis
                      type="number"
                      dataKey="t"
                      scale="time"
                      domain={[chart.min, chart.max]}
                      tickFormatter={(t: number) =>
                        new Date(t).toLocaleDateString("en-GB", { month: "2-digit", year: "numeric" })
                      }
                      tick={{ fontSize: 12, fill: "var(--bs-secondary-color)" }}
                      tickLine={false}
                      axisLine={{ stroke: "var(--bs-border-color)" }}
                    />
                    <YAxis
                      domain={[0, 100]}
                      ticks={[0, 25, 50, 75, 100]}
                      unit="%"
                      tick={{ fontSize: 12, fill: "var(--bs-secondary-color)" }}
                      tickLine={false}
                      axisLine={false}
                      width={44}
                    />
                    <Tooltip
                      labelFormatter={(_, payload) => payload?.[0]?.payload?.label ?? ""}
                      formatter={(v, name) => [`${v}%`, name === "actual" ? t("Actual") : t("Planned")]}
                      contentStyle={{ background: "var(--bs-body-bg)", borderColor: "var(--bs-border-color)", fontSize: 12 }}
                    />
                    <ReferenceLine
                      x={Date.now()}
                      stroke="var(--bs-border-color)"
                      label={{ value: t("Today"), position: "insideTopRight", fontSize: 11, fill: "var(--bs-secondary-color)" }}
                    />
                    {chart.hasPlan && (
                      <Line dataKey="planned" connectNulls stroke="var(--bs-secondary-color)" strokeWidth={2} strokeDasharray="5 3" dot={false} isAnimationActive={false} />
                    )}
                    <Line dataKey="actual" connectNulls stroke="var(--bs-primary)" strokeWidth={2} dot={{ r: 4, strokeWidth: 2, fill: "var(--bs-body-bg)" }} activeDot={{ r: 5 }} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              </figure>
            </>
          )}
        </div>
      </div>

      <LocationCard project={project} canEdit={can("edit")} onSaved={refresh} />

      <MilestonesCard
        projectId={project.id}
        milestones={milestones}
        currentStage={project.stage}
        canCreate={can("create")}
        canEdit={can("edit")}
        canDelete={can("delete")}
        onChanged={refresh}
      />

      <ReportsCard
        project={project}
        reports={reports}
        canCreate={can("create")}
        canDelete={can("delete")}
        onChanged={refresh}
      />

      <EvidenceCard project={project} docs={docs} canUpload={canUpload} onChanged={refresh} />

      {!asPartner(project.ministry) && <PublicationCard projectId={project.id} />}
    </div>
  );
}

// ---------------------------------------------------------------------------
function DatesCard({
  project,
  canEdit,
  onSaved,
}: {
  project: Project;
  canEdit: boolean;
  onSaved: (message: string) => Promise<void>;
}) {
  const { t } = useI18n();
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({
    planned_start: "",
    planned_end: "",
    actual_start: "",
    actual_end: "",
    reason: "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const s = project.schedule;

  function start() {
    setForm({
      planned_start: project.planned_start ?? "",
      planned_end: project.planned_end ?? "",
      actual_start: project.actual_start ?? "",
      actual_end: project.actual_end ?? "",
      reason: "",
    });
    setError("");
    setEditing(true);
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const body = Object.fromEntries(
        Object.entries(form).map(([k, v]) => [k, k === "reason" ? v : v || null]),
      );
      await apiFetch(`/api/projects/${project.id}/`, { method: "PATCH", body: JSON.stringify(body) });
      setEditing(false);
      await onSaved(t("Project dates saved."));
    } catch (err) {
      setError(errorText(err, t("Could not save the dates.")));
    } finally {
      setBusy(false);
    }
  }

  const field = (key: keyof typeof form, label: string) => (
    <div className="col-6">
      <label className="form-label small mb-1" htmlFor={`d-${key}`}>
        {t(label)}
      </label>
      <input
        id={`d-${key}`}
        type="date"
        className="form-control form-control-sm"
        value={form[key]}
        max={key.startsWith("actual") ? todayIso() : undefined}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
      />
    </div>
  );

  return (
    <div className="card h-100">
      <div className="card-body">
        <div className="d-flex justify-content-between align-items-center">
          <h2 className="h6 mb-2">{t("Schedule")}</h2>
          {canEdit && !editing && (
            <button type="button" className="btn btn-sm btn-link p-0" onClick={start}>
              {t("Edit dates")}
            </button>
          )}
        </div>
        {editing ? (
          <form className="row g-2" onSubmit={save}>
            {field("planned_start", t("Planned start"))}
            {field("planned_end", t("Planned end"))}
            {field("actual_start", t("Actual start"))}
            {field("actual_end", t("Actual end"))}
            <div className="col-12">
              <label className="form-label small mb-1" htmlFor="d-reason">
                {t("Reason for the change (optional)")}
              </label>
              <input
                id="d-reason"
                className="form-control form-control-sm"
                maxLength={500}
                placeholder={t("e.g. Extension approved after rainy season")}
                value={form.reason}
                onChange={(e) => setForm({ ...form, reason: e.target.value })}
              />
            </div>
            {error && <div className="col-12 text-danger small" role="alert">{error}</div>}
            <div className="col-12 d-flex gap-2">
              <button className="btn btn-sm btn-primary" disabled={busy}>
                {t("Save")}
              </button>
              <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setEditing(false)}>
                {t("Cancel")}
              </button>
            </div>
          </form>
        ) : (
          <dl className="row small mb-0">
            <dt className="col-5 fw-normal text-secondary">{t("Planned")}</dt>
            <dd className="col-7">
              {day(project.planned_start)} → {day(project.planned_end)}
            </dd>
            <dt className="col-5 fw-normal text-secondary">{t("Actual")}</dt>
            <dd className="col-7">
              {day(project.actual_start)} → {project.actual_end ? day(project.actual_end) : t("ongoing")}
            </dd>
            <dt className="col-5 fw-normal text-secondary">{t("Status")}</dt>
            <dd className="col-7">
              <ScheduleBadge schedule={s} />
              {s.overdue_milestones > 0 && (
                <span className="d-block text-secondary mt-1">
                  {t("Overdue milestones: {n}", { n: s.overdue_milestones })}
                </span>
              )}
            </dd>
          </dl>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
function MilestonesCard({
  projectId,
  milestones,
  currentStage,
  canCreate,
  canEdit,
  canDelete,
  onChanged,
}: {
  projectId: number;
  milestones: Milestone[];
  currentStage: string;
  canCreate: boolean;
  canEdit: boolean;
  canDelete: boolean;
  onChanged: (message: string) => Promise<void>;
}) {
  const { t } = useI18n();
  const { ask } = useAsk();
  const [adding, setAdding] = useState(false);
  const [title, setTitle] = useState("");
  const [stage, setStage] = useState("");
  const [due, setDue] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiFetch("/api/project-milestones/", {
        method: "POST",
        body: JSON.stringify({ project: projectId, title, stage, due_date: due }),
      });
      setAdding(false);
      setTitle("");
      setDue("");
      await onChanged(t("Milestone \"{title}\" added.", { title }));
    } catch (err) {
      setError(errorText(err, t("Could not add the milestone.")));
    } finally {
      setBusy(false);
    }
  }

  async function complete(m: Milestone) {
    try {
      await apiFetch(`/api/project-milestones/${m.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ completed_on: todayIso() }),
      });
      await onChanged(t("Milestone \"{title}\" marked complete today.", { title: m.title }));
    } catch (err) {
      setError(errorText(err, t("Could not update the milestone.")));
    }
  }

  async function remove(m: Milestone) {
    if (!(await ask({ title: t("Delete the milestone \"{title}\"?", { title: m.title }), action: t("c.delete"), danger: true }))) return;
    try {
      await apiFetch(`/api/project-milestones/${m.id}/`, { method: "DELETE" });
      await onChanged(t("Milestone \"{title}\" deleted.", { title: m.title }));
    } catch (err) {
      setError(errorText(err, t("Could not delete the milestone.")));
    }
  }

  return (
    <div className="card mb-3">
      <div className="card-header bg-transparent d-flex justify-content-between align-items-center">
        <h2 className="h6 mb-0">{t("Milestones")}</h2>
        {canCreate && (
          <button
            type="button"
            className="btn btn-sm btn-outline-primary"
            aria-expanded={adding}
            onClick={() => {
              setAdding(!adding);
              setStage(currentStage);
              setError("");
            }}
          >
            {adding ? t("Cancel") : t("Add milestone")}
          </button>
        )}
      </div>
      {adding && (
        <form className="card-body border-bottom row g-2 align-items-end" onSubmit={add}>
          <div className="col-md-5">
            <label className="form-label small mb-1" htmlFor="m-title">
              {t("Milestone")}
            </label>
            <input id="m-title" required maxLength={255} className="form-control form-control-sm" value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div className="col-md-3">
            <label className="form-label small mb-1" htmlFor="m-stage">
              {t("Stage")}
            </label>
            <select id="m-stage" className="form-select form-select-sm" value={stage} onChange={(e) => setStage(e.target.value)}>
              <option value="">—</option>
              {STAGES.map((st) => (
                <option key={st.code} value={st.code}>
                  {t(st.label)}
                </option>
              ))}
            </select>
          </div>
          <div className="col-md-2">
            <label className="form-label small mb-1" htmlFor="m-due">
              {t("Due")}
            </label>
            <input id="m-due" type="date" required className="form-control form-control-sm" value={due} onChange={(e) => setDue(e.target.value)} />
          </div>
          <div className="col-md-2">
            <button className="btn btn-sm btn-primary w-100" disabled={busy}>
              {t("Add")}
            </button>
          </div>
        </form>
      )}
      {error && <div className="card-body py-2 text-danger small" role="alert">{error}</div>}
      {milestones.length === 0 ? (
        <div className="card-body text-secondary small">{t("No milestones yet.")}</div>
      ) : (
        <div className="table-responsive">
          <table className="table align-middle mb-0">
            <thead>
              <tr>
                <th scope="col">{t("Milestone")}</th>
                <th scope="col">{t("Stage")}</th>
                <th scope="col">{t("Due")}</th>
                <th scope="col">{t("Status")}</th>
                <th scope="col" className="text-end">
                  <span className="visually-hidden">{t("Actions")}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {milestones.map((m) => (
                <tr key={m.id}>
                  <td>{m.title}</td>
                  <td className="text-secondary">{t(m.stage_display || "—")}</td>
                  <td className="text-nowrap">{day(m.due_date)}</td>
                  <td className="small">
                    {m.completed_on ? (
                      <span className={m.completed_late ? "text-warning-emphasis" : "text-success-emphasis"}>
                        <i className={`bi ${m.completed_late ? "bi-check-circle" : "bi-check-circle-fill"} me-1`} aria-hidden="true" />
                        {t("Done")} {day(m.completed_on)}
                        {m.completed_late ? " (late)" : ""}
                      </span>
                    ) : m.overdue ? (
                      <span className="text-danger-emphasis">
                        <i className="bi bi-x-octagon-fill me-1" aria-hidden="true" />
                        {t("Overdue")}
                      </span>
                    ) : (
                      <span className="text-secondary">
                        <i className="bi bi-circle me-1" aria-hidden="true" />
                        {t("Upcoming")}
                      </span>
                    )}
                  </td>
                  <td className="text-end text-nowrap">
                    {canEdit && !m.completed_on && (
                      <button type="button" className="btn btn-sm btn-link" onClick={() => complete(m)}>
                        {t("Mark complete")}
                      </button>
                    )}
                    {canDelete && (
                      <button type="button" className="btn btn-sm btn-link text-danger" onClick={() => remove(m)}>
                        {t("Delete")}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
function ReportsCard({
  project,
  reports,
  canCreate,
  canDelete,
  onChanged,
}: {
  project: Project;
  reports: ProgressReport[];
  canCreate: boolean;
  canDelete: boolean;
  onChanged: (message: string) => Promise<void>;
}) {
  const { t } = useI18n();
  const { ask } = useAsk();
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState({ report_date: "", stage: "", physical_progress: "", summary: "", issues: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function open() {
    setForm({
      report_date: todayIso(),
      stage: project.stage || "planning",
      physical_progress: project.physical_progress !== null ? String(project.physical_progress) : "0",
      summary: "",
      issues: "",
    });
    setError("");
    setAdding(!adding);
  }

  async function add(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiFetch("/api/progress-reports/", {
        method: "POST",
        body: JSON.stringify({ ...form, project: project.id, physical_progress: Number(form.physical_progress) }),
      });
      setAdding(false);
      await onChanged(t("Progress report added. Stage and physical progress follow the latest report."));
    } catch (err) {
      setError(errorText(err, t("Could not add the report.")));
    } finally {
      setBusy(false);
    }
  }

  async function remove(r: ProgressReport) {
    if (!(await ask({ title: t("Delete the report of {a}?", { a: day(r.report_date) }), action: t("c.delete"), danger: true }))) return;
    try {
      await apiFetch(`/api/progress-reports/${r.id}/`, { method: "DELETE" });
      await onChanged(t("Report deleted. Stage and progress now follow the previous report."));
    } catch (err) {
      setError(errorText(err, t("Could not delete the report.")));
    }
  }

  return (
    <div className="card mb-3">
      <div className="card-header bg-transparent d-flex justify-content-between align-items-center">
        <h2 className="h6 mb-0">{t("Progress reports")}</h2>
        {canCreate && (
          <button type="button" className="btn btn-sm btn-outline-primary" aria-expanded={adding} onClick={open}>
            {adding ? t("Cancel") : t("Add report")}
          </button>
        )}
      </div>
      {adding && (
        <form className="card-body border-bottom row g-2" onSubmit={add}>
          <div className="col-md-3">
            <label className="form-label small mb-1" htmlFor="r-date">
              {t("Report date")}
            </label>
            <input id="r-date" type="date" required max={todayIso()} className="form-control form-control-sm" value={form.report_date} onChange={(e) => setForm({ ...form, report_date: e.target.value })} />
          </div>
          <div className="col-md-3">
            <label className="form-label small mb-1" htmlFor="r-stage">
              {t("Stage")}
            </label>
            <select id="r-stage" required className="form-select form-select-sm" value={form.stage} onChange={(e) => setForm({ ...form, stage: e.target.value })}>
              {STAGES.map((st) => (
                <option key={st.code} value={st.code}>
                  {t(st.label)}
                </option>
              ))}
            </select>
          </div>
          <div className="col-md-2">
            <label className="form-label small mb-1" htmlFor="r-pct">
              {t("Physical progress %")}
            </label>
            <input id="r-pct" type="number" min={0} max={100} required className="form-control form-control-sm" value={form.physical_progress} onChange={(e) => setForm({ ...form, physical_progress: e.target.value })} />
          </div>
          <div className="col-12">
            <label className="form-label small mb-1" htmlFor="r-summary">
              {t("What happened")}
            </label>
            <textarea id="r-summary" required rows={2} className="form-control form-control-sm" value={form.summary} onChange={(e) => setForm({ ...form, summary: e.target.value })} />
          </div>
          <div className="col-12">
            <label className="form-label small mb-1" htmlFor="r-issues">
              {t("Issues, risks and causes of delay (optional)")}
            </label>
            <textarea id="r-issues" rows={2} className="form-control form-control-sm" value={form.issues} onChange={(e) => setForm({ ...form, issues: e.target.value })} />
          </div>
          {error && <div className="col-12 text-danger small" role="alert">{error}</div>}
          <div className="col-12">
            <button className="btn btn-sm btn-primary" disabled={busy}>
              {t("Save report")}
            </button>
          </div>
        </form>
      )}
      {!adding && error && <div className="card-body py-2 text-danger small" role="alert">{error}</div>}
      {reports.length === 0 ? (
        <div className="card-body text-secondary small">{t("No progress reports yet.")}</div>
      ) : (
        <ol className="list-group list-group-flush">
          {reports.map((r) => (
            <li key={r.id} className="list-group-item bg-transparent">
              <div className="d-flex flex-wrap justify-content-between gap-2">
                <div>
                  <span className="fw-semibold">{day(r.report_date)}</span>
                  <span className="text-secondary">
                    {" "}
                    · {t(r.stage_display)} · {r.physical_progress}% · {r.recorded_by_name ?? "—"}
                  </span>
                </div>
                {canDelete && (
                  <button type="button" className="btn btn-sm btn-link text-danger p-0" onClick={() => remove(r)}>
                    {t("Delete")}
                  </button>
                )}
              </div>
              <div className="small mt-1">{r.summary}</div>
              {r.issues && (
                <div className="small mt-1 text-warning-emphasis">
                  <i className="bi bi-exclamation-triangle-fill me-1" aria-hidden="true" />
                  {r.issues}
                </div>
              )}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
function EvidenceCard({
  project,
  docs,
  canUpload,
  onChanged,
}: {
  project: Project;
  docs: Doc[];
  canUpload: boolean;
  onChanged: (message: string) => Promise<void>;
}) {
  const { t } = useI18n();
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("evidence");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function upload(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    const fd = new FormData();
    fd.append("title", title || file.name);
    fd.append("category", category);
    fd.append("ministry", String(project.ministry));
    fd.append("entity_type", "proposals.projectproposal");
    fd.append("entity_id", String(project.id));
    fd.append("file", file);
    try {
      await apiUpload("/api/documents/", fd);
      setTitle("");
      setFile(null);
      (e.target as HTMLFormElement).reset();
      await onChanged(t("Document attached to the project."));
    } catch (err) {
      setError(errorText(err, t("Could not upload the file.")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <div className="card-header bg-transparent">
        <h2 className="h6 mb-0">{t("Evidence and field documents")}</h2>
      </div>
      {canUpload && (
        <form className="card-body border-bottom row g-2 align-items-end" onSubmit={upload}>
          <div className="col-md-4">
            <label className="form-label small mb-1" htmlFor="e-file">
              {t("File (photo, report, contract)")}
            </label>
            <input id="e-file" type="file" required className="form-control form-control-sm" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </div>
          <div className="col-md-4">
            <label className="form-label small mb-1" htmlFor="e-title">
              {t("Title")}
            </label>
            <input id="e-title" className="form-control form-control-sm" placeholder={t("Defaults to the file name")} value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div className="col-md-2">
            <label className="form-label small mb-1" htmlFor="e-cat">
              {t("Type")}
            </label>
            <select id="e-cat" className="form-select form-select-sm" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="evidence">{t("Evidence")}</option>
              <option value="report">{t("Report")}</option>
              <option value="contract">{t("Contract")}</option>
              <option value="other">{t("Other")}</option>
            </select>
          </div>
          <div className="col-md-2">
            <button className="btn btn-sm btn-primary w-100" disabled={busy || !file}>
              {t("Upload")}
            </button>
          </div>
          {error && <div className="col-12 text-danger small" role="alert">{error}</div>}
        </form>
      )}
      {docs.length === 0 ? (
        <div className="card-body text-secondary small">{t("No documents attached.")}</div>
      ) : (
        <ul className="list-group list-group-flush">
          {docs.map((d) => (
            <li key={d.id} className="list-group-item bg-transparent d-flex justify-content-between align-items-center small">
              <span>
                <i className="bi bi-paperclip me-1" aria-hidden="true" />
                {d.title}
                <span className="text-secondary"> · {t(d.category_display)} · {day(d.created_at.slice(0, 10))}</span>
              </span>
              <a href={d.download_url} className="btn btn-sm btn-link">
                {t("Download")}
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
