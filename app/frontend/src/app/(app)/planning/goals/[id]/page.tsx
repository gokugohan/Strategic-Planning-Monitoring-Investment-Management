"use client";

/*
 * Goal detail (TOR: Mid-Term Goals and Goal Detail modules): target year,
 * responsible institutions, indicators, milestones, progress updates and
 * supporting documents of one strategic goal.
 */

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import ExportButtons from "@/components/export/ExportButtons";
import { DocumentsCard, type Doc } from "@/components/goals/DocumentsCard";
import { InstitutionsCard } from "@/components/goals/InstitutionsCard";
import { MilestonesCard } from "@/components/goals/MilestonesCard";
import { PlanStatusChip } from "@/components/goals/PlanStatusChip";
import { UpdatesCard } from "@/components/goals/UpdatesCard";
import { IndicatorTable } from "@/components/programmes/IndicatorTable";
import { ApiError, apiFetch, type Paginated } from "@/lib/api";
import { day, type GoalOverview, type Milestone, type ProgressUpdate } from "@/lib/goals";
import { usePageName } from "@/lib/pageName";
import { useCan, type Scope } from "@/lib/permissions";
import { useI18n } from "@/lib/i18n";
import { useRecordAddress, useRecordId } from "@/lib/recordPath";

type Listed<T> = T[] | Paginated<T>;
const rows = <T,>(d: Listed<T>) => (Array.isArray(d) ? d : d.results);

function mayAct(scope: Scope, ministry: number | undefined, own: number | null) {
  return scope === "national" || (scope === "ministry" && ministry === own);
}

function Tile({ label, children, note }: { label: string; children: React.ReactNode; note?: React.ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="col-6 col-xl-3">
      <div className="card h-100">
        <div className="card-body py-3">
          <div className="small text-secondary">{t(label)}</div>
          <div className="fs-4 fw-semibold">{children}</div>
          {note && <div className="small text-secondary">{note}</div>}
        </div>
      </div>
    </div>
  );
}

export default function GoalDetailPage() {
  const { t } = useI18n();
  const id = useRecordId();
  const { scope, ownMinistry } = useCan();
  const pageRef = useRef<HTMLDivElement>(null);

  const [data, setData] = useState<GoalOverview | null>(null);
  const [milestones, setMilestones] = useState<Milestone[]>([]);
  const [updates, setUpdates] = useState<ProgressUpdate[]>([]);
  const [docs, setDocs] = useState<Doc[]>([]);
  const [ministries, setMinistries] = useState<{ id: number; name: string }[]>([]);
  const [error, setError] = useState("");
  const [missing, setMissing] = useState(false);
  usePageName(data?.goal.code || data?.goal.title);
  useRecordAddress("/planning/goals", data?.goal);
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    const [overview, ms, us, ds] = await Promise.all([
      apiFetch<GoalOverview>(`/api/strategic-goals/${id}/overview/`),
      apiFetch<Listed<Milestone>>(`/api/goal-milestones/?goal=${id}&page_size=500`),
      apiFetch<Listed<ProgressUpdate>>(`/api/goal-updates/?goal=${id}&page_size=500`),
      apiFetch<Listed<Doc>>(`/api/documents/?entity_type=planning.strategicgoal&entity_id=${id}&page_size=500`).catch(() => [] as Doc[]),
    ]);
    setData(overview);
    setMilestones(rows(ms));
    setUpdates(rows(us));
    setDocs(rows(ds));
  }, [id]);

  useEffect(() => {
    load().catch((err) => {
      const gone = err instanceof ApiError && err.status === 404;
      setMissing(gone);
      setError(
        gone
          ? t("This goal does not exist, or it belongs to a ministry you cannot see.")
          : t("The goal could not be loaded."),
      );
    });
    apiFetch<Listed<{ id: number; name: string }>>("/api/ministries/?page_size=200")
      .then((d) => setMinistries(rows(d)))
      .catch(() => {});
  }, [load]);

  async function changed(message: string) {
    await load();
    setNotice(message);
  }

  const back = (
    <Link href="/planning/strategy" className="small" data-export-ignore>
      {t("← Strategic planning")}
    </Link>
  );
  if (error)
    return (
      <div>
        {back}
        {missing ? (
          <div className="alert alert-warning mt-3" role="alert">{error}</div>
        ) : (
          <LoadFailed className="mt-3" text={error} />
        )}
      </div>
    );
  if (!data) return <div className="text-secondary">{t("Loading…")}</div>;

  const { goal, indicator_summary: ind, milestones: ms } = data;
  const canDelete = mayAct(scope("goal_monitoring", "delete"), goal.ministry, ownMinistry);
  const canUpload = mayAct(scope("document", "create"), goal.ministry, ownMinistry);
  const others = ministries.filter((m) => m.id !== goal.ministry);

  return (
    <div ref={pageRef}>
      {back}
      <div className="d-flex flex-wrap justify-content-between align-items-start gap-2 mt-2 mb-3">
        <div>
          <div className="small text-secondary mb-1">
            {t(goal.framework_display)}
            {goal.code ? ` · ${goal.code}` : ""}
          </div>
          <h1 className="h3 fw-semibold mb-1">{goal.title}</h1>
          <div className="d-flex flex-wrap gap-3 small">
            <PlanStatusChip status={goal.status} label={t(goal.status_display)} />
            <span className="text-secondary">{t("Target year")} {goal.target_year ?? "not set"}</span>
            <span className="text-secondary">{t("Lead:")} {goal.ministry_name}</span>
          </div>
        </div>
        <ExportButtons target={pageRef} title={`${goal.code || t("Goal")} ${goal.title}`} />
      </div>

      {goal.description && <p className="mb-3" style={{ maxWidth: 900 }}>{goal.description}</p>}
      {notice && (
        <div className="alert alert-success py-2 small d-flex justify-content-between" role="status" data-export-ignore>
          {notice}
          <button type="button" className="btn-close btn-sm" aria-label={t("Close")} onClick={() => setNotice("")} />
        </div>
      )}

      <div className="row g-3 mb-3">
        <Tile label={t("Indicator achievement")} note={t("{with_data} of {indicator_count} indicators with data", { with_data: ind.with_data, indicator_count: ind.indicator_count })}>
          {ind.achievement === null ? "—" : `${ind.achievement}%`}
        </Tile>
        {data.monitoring_visible && <>
        <Tile label={t("Milestones completed")} note={ms.next_due ? t("Next: {title}, {b}", { title: ms.next_due.title, b: day(ms.next_due.due_date) }) : t("None open")}>
          {t("c.of", { a: ms.completed, b: ms.total })}
        </Tile>
        <Tile label={t("Overdue milestones")} note={ms.overdue ? t("Past their due date and not completed") : t("None overdue")}>
          {ms.overdue > 0 ? (
            <span className="text-danger-emphasis">
              <i className="bi bi-x-octagon-fill me-1 fs-5" aria-hidden="true" />
              {ms.overdue}
            </span>
          ) : (
            0
          )}
        </Tile>
        <Tile label={t("Latest progress update")} note={data.latest_update ? data.latest_update.status_display : t("No update yet")}>
          {data.latest_update ? day(data.latest_update.report_date) : "—"}
        </Tile>
        </>}
      </div>

      <div className="row g-3">
        {data.monitoring_visible && <div className="col-xl-8">
          <MilestonesCard
            goalId={goal.id}
            leadName={goal.ministry_name}
            milestones={milestones}
            ministries={others}
            canCreate={data.can_monitor}
            canEdit={mayAct(scope("goal_monitoring", "edit"), goal.ministry, ownMinistry)}
            canDelete={canDelete}
            onChanged={changed}
          />
          <UpdatesCard goalId={goal.id} updates={updates} canCreate={data.can_monitor} canDelete={canDelete} onChanged={changed} />
        </div>}
        <div className={data.monitoring_visible ? "col-xl-4" : "col-12"}>
          <InstitutionsCard key={`${goal.id}-${goal.supporting_ministries.join(",")}-${goal.other_institutions}`} goal={goal} ministries={ministries} canEdit={data.can_edit} onChanged={changed} />
          <div className="card mb-3">
            <div className="card-header bg-transparent d-flex justify-content-between align-items-center">
              <h2 className="h6 mb-0">{t("Results chain")}</h2>
              <Link href="/planning/results-chain" className="small" data-export-ignore>
                {t("Manage")}
              </Link>
            </div>
            {data.chain.length === 0 ? (
              <div className="card-body small text-secondary">{t("No outcomes recorded under this goal yet.")}</div>
            ) : (
              <ul className="list-group list-group-flush small">
                {data.chain.map((o) => (
                  <li key={o.id} className="list-group-item bg-transparent">
                    <div className="fw-medium">
                      <span className="text-secondary">{t("Outcome ·")} </span>
                      {o.code ? `${o.code} ` : ""}
                      {o.title}
                    </div>
                    {o.objectives.length > 0 && (
                      <ul className="list-unstyled ms-3 mt-1 mb-0">
                        {o.objectives.map((ob) => (
                          <li key={ob.id} className="mb-1">
                            <span className="text-secondary">{t("Objective ·")} </span>
                            {ob.title}
                            {ob.programmes.length > 0 && (
                              <ul className="list-unstyled ms-3 mb-0">
                                {ob.programmes.map((p) => (
                                  <li key={p.id}>
                                    <i className="bi bi-arrow-return-right text-secondary me-1" aria-hidden="true" />
                                    {p.title}
                                  </li>
                                ))}
                              </ul>
                            )}
                          </li>
                        ))}
                      </ul>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
          {data.monitoring_visible && <DocumentsCard entityType="planning.strategicgoal" entityId={goal.id} ministry={goal.ministry} docs={docs} canUpload={canUpload} onChanged={changed} />}
        </div>
      </div>

      <div className="card">
        <div className="card-header bg-transparent">
          <h2 className="h6 mb-0">{t("Indicators")}</h2>
        </div>
        <div className="card-body pb-0">
          <IndicatorTable indicators={data.indicators} />
        </div>
      </div>
    </div>
  );
}
