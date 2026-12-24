"use client";

/*
 * Indicator drill-down: the definition (with its version), actual values over
 * time against baseline and target, and each recorded value's change history.
 * Corrections and deletions of recorded values require a reason (§8.4, §14).
 */

import Link from "next/link";
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { LoadFailed } from "@/components/LoadFailed";
import ExportButtons from "@/components/export/ExportButtons";
import { useYearlyTargets, YearlyTargets } from "@/components/YearlyTargets";
import { ApiError, apiFetch, downloadFile, type Paginated } from "@/lib/api";
import { usePageName } from "@/lib/pageName";
import { useCan, type Scope } from "@/lib/permissions";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";
import { useRecordAddress, useRecordId } from "@/lib/recordPath";

interface Indicator {
  id: number;
  code: string;
  name: string;
  description: string;
  unit: string;
  formula: string;
  direction: string;
  direction_display: string;
  frequency: string;
  frequency_display: string;
  status_display: string;
  ministry: number;
  ministry_name: string;
  goal_title: string | null;
  program_title: string | null;
  baseline_value: string | null;
  baseline_year: number | null;
  target_value: string | null;
  target_year: number | null;
  valid_min: string | null;
  valid_max: string | null;
  version: number;
  is_public: boolean;
  counts_people: boolean;
  hides_small_groups: boolean;
  updated_at: string;
}

interface Value {
  id: number;
  period_year: number;
  period_quarter: number | null;
  dimension: string;
  category: string;
  value: string;
  source: string;
  created_at: string;
  status: "pending" | "approved" | "returned";
  review_comment: string;
}

interface HistoryEntry {
  id: number;
  action: string;
  actor_name: string | null;
  changes: Record<string, { from?: string | null; to?: string | null }>;
  reason: string;
  created_at: string;
}

type Panel = { id: number; kind: "edit" | "delete" | "history" } | null;

const ACTION_LABEL: Record<string, string> = {
  create: "Recorded",
  update: "Changed",
  delete: "Deleted",
  restore: "Restored",
};

// Fields shown in a history entry, with readable names. Bookkeeping fields
// (ids, timestamps, soft-delete flags) are left out.
const FIELD_LABEL: Record<string, string> = {
  value: "Value",
  period_year: "Year",
  period_quarter: "Quarter",
  dimension: "Dimension",
  category: "Category",
  name: "Name",
  description: "Description",
  unit: "Unit",
  formula: "Formula",
  direction: "Direction",
  frequency: "Frequency",
  baseline_value: "Baseline",
  baseline_year: "Baseline year",
  target_value: "Target",
  target_year: "Target year",
  disaggregations: "Disaggregations",
  status: "Status",
  version: "Version",
  review_comment: "Comment",
};

function period(v: { period_year: number; period_quarter: number | null }) {
  return `${v.period_year}${v.period_quarter ? ` Q${v.period_quarter}` : ""}`;
}

/** Position on a continuous time axis, in years: a quarterly value sits at the
 * middle of its quarter, an annual value at the middle of its year. */
function timePosition(v: { period_year: number; period_quarter: number | null }) {
  return v.period_quarter ? v.period_year + (v.period_quarter - 0.5) / 4 : v.period_year + 0.5;
}

function num(s: string | null | undefined): string {
  if (s === null || s === undefined || s === "") return "—";
  const n = Number(s);
  return Number.isFinite(n) ? n.toLocaleString("en-US", { maximumFractionDigits: 4 }) : s;
}

function when(iso: string) {
  return new Date(iso).toLocaleString("en-GB", { dateStyle: "short", timeStyle: "short" });
}

function mayAct(scope: Scope, recordMinistry: number | undefined, own: number | null) {
  return scope === "national" || (scope === "ministry" && recordMinistry === own);
}

function HistoryList({ entries }: { entries: HistoryEntry[] | null | "failed" }) {
  const { t } = useI18n();
  if (entries === "failed") return <div className="text-danger small" role="alert">{t("c.loadFailed")}</div>;
  if (entries === null) return <div className="text-secondary small">{t("Loading history…")}</div>;
  if (entries.length === 0) return <div className="text-secondary small">{t("No history recorded.")}</div>;
  return (
    <ol className="list-unstyled mb-0 small">
      {entries.map((h) => {
        const changed = Object.entries(h.changes).filter(([f]) => f in FIELD_LABEL);
        return (
          <li key={h.id} className="mb-2 pb-2 border-bottom">
            <div>
              <span className="fw-semibold">{t(ACTION_LABEL[h.action] ?? h.action)}</span>
              <span className="text-secondary">
                {" "}
                {h.actor_name ?? "—"} · {when(h.created_at)}
              </span>
            </div>
            {h.action === "update" &&
              changed.map(([f, c]) => (
                <div key={f}>
                  {t(FIELD_LABEL[f])}: <span className="text-decoration-line-through text-secondary">{num(c.from)}</span>{" "}
                  → <span className="fw-medium">{num(c.to)}</span>
                </div>
              ))}
            {h.reason && (
              <div className="text-secondary">
                <i className="bi bi-chat-left-text me-1" aria-hidden="true" />
                {t("Reason:")} {h.reason}
              </div>
            )}
          </li>
        );
      })}
    </ol>
  );
}

export default function IndicatorDetailPage() {
  const { t } = useI18n();
  const id = useRecordId();
  const { scope, ownMinistry, asPartner } = useCan();

  const [indicator, setIndicator] = useState<Indicator | null>(null);
  const [values, setValues] = useState<Value[]>([]);
  const { targets, failed: targetsFailed, reload: reloadTargets } = useYearlyTargets(id);
  const [loadError, setLoadError] = useState("");
  const [missing, setMissing] = useState(false);
  usePageName(indicator?.code);
  useRecordAddress("/planning/indicators", indicator && { id: indicator.id, title: indicator.name });
  const [loading, setLoading] = useState(true);

  const [panel, setPanel] = useState<Panel>(null);
  const [history, setHistory] = useState<HistoryEntry[] | null | "failed">(null);
  const [newValue, setNewValue] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState("");
  const [notice, setNotice] = useState("");

  const [showDefinitionHistory, setShowDefinitionHistory] = useState(false);
  const [definitionHistory, setDefinitionHistory] = useState<HistoryEntry[] | null | "failed">(null);

  const load = useCallback(async () => {
    const [ind, vals] = await Promise.all([
      apiFetch<Indicator>(`/api/indicators/${id}/`),
      apiFetch<Paginated<Value>>(`/api/indicator-values/?indicator=${id}&page_size=1000`),
    ]);
    setIndicator(ind);
    // Newest period first; within a period the total, then its breakdowns.
    setValues(
      [...vals.results].sort(
        (a, b) =>
          b.period_year - a.period_year ||
          (b.period_quarter ?? 0) - (a.period_quarter ?? 0) ||
          a.dimension.localeCompare(b.dimension) ||
          a.category.localeCompare(b.category),
      ),
    );
  }, [id]);

  useEffect(() => {
    load()
      .catch((err) => {
        const gone = err instanceof ApiError && err.status === 404;
        setMissing(gone);
        setLoadError(
          gone
            ? t("This indicator does not exist or is outside your ministry.")
            : t("Failed to load the indicator."),
        );
      })
      .finally(() => setLoading(false));
  }, [load]);

  const canEdit = mayAct(scope("indicator_value", "edit"), indicator?.ministry, ownMinistry);
  const canDelete = mayAct(scope("indicator_value", "delete"), indicator?.ministry, ownMinistry);
  // Publishing as open data is a national decision (the server checks too).
  const canPublish = scope("indicator", "edit") === "national";
  const chartRef = useRef<HTMLDivElement>(null);
  const [sheetBusy, setSheetBusy] = useState(false);
  const [topError, setTopError] = useState("");

  async function toggle(field: "is_public" | "counts_people") {
    if (!indicator) return;
    setTopError("");
    try {
      const next = await apiFetch<Indicator>(`/api/indicators/${indicator.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ [field]: !indicator[field] }),
      });
      setIndicator(next);
    } catch (err) {
      setTopError(errorText(err, t("Could not save the change.")));
    }
  }

  async function downloadSheet() {
    if (!indicator) return;
    setSheetBusy(true);
    setTopError("");
    try {
      await downloadFile(`/api/reports/indicator-sheets/?indicator=${indicator.id}`, `indicator-sheet-${indicator.code}.pdf`);
    } catch {
      setTopError(t("Could not prepare the indicator sheet."));
    } finally {
      setSheetBusy(false);
    }
  }

  // Data-quality problems of a recorded value (entered before the checks
  // existed, or before the indicator's range was set). Shown in the table.
  const issuesOf = useCallback(
    (v: Value): string[] => {
      if (!indicator) return [];
      const issues: string[] = [];
      if (indicator.frequency === "annual" && v.period_quarter)
        issues.push(t("Quarterly value on an annual indicator"));
      const n = Number(v.value);
      if (
        (indicator.valid_min !== null && n < Number(indicator.valid_min)) ||
        (indicator.valid_max !== null && n > Number(indicator.valid_max))
      )
        issues.push(t("Outside the valid range"));
      return issues;
    },
    [indicator],
  );

  // Totals only (no disaggregation) that match the indicator's frequency,
  // oldest first, for the trend line.
  const plotted = useMemo(
    () =>
      values.filter(
        (v) => v.dimension === "" && v.status === "approved" && !(indicator?.frequency === "annual" && v.period_quarter),
      ),
    [values, indicator],
  );
  const notPlotted = values.filter((v) => v.dimension === "" && v.status === "approved").length - plotted.length;
  const series = useMemo(
    () =>
      [...plotted]
        .sort((a, b) => a.period_year - b.period_year || (a.period_quarter ?? 0) - (b.period_quarter ?? 0))
        .map((v) => ({ x: timePosition(v), period: period(v), value: Number(v.value) })),
    [plotted],
  );
  // One tick per calendar year, at mid-year, so each year gets equal width.
  const years = useMemo(() => {
    if (series.length === 0) return [] as number[];
    const first = Math.floor(series[0].x);
    const last = Math.floor(series[series.length - 1].x);
    return Array.from({ length: last - first + 1 }, (_, i) => first + i);
  }, [series]);

  function openPanel(next: Panel, current?: Value) {
    if (panel && next && panel.id === next.id && panel.kind === next.kind) {
      setPanel(null);
      return;
    }
    setPanel(next);
    setReason("");
    setFormError("");
    setNotice("");
    setNewValue(current ? String(Number(current.value)) : "");
    if (next?.kind === "history") {
      setHistory(null);
      apiFetch<HistoryEntry[]>(`/api/indicator-values/${next.id}/history/`)
        .then(setHistory)
        .catch(() => setHistory("failed"));
    }
  }

  async function saveEdit(e: React.FormEvent, v: Value) {
    e.preventDefault();
    setBusy(true);
    setFormError("");
    try {
      const updated = await apiFetch<Value>(`/api/indicator-values/${v.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ value: newValue, reason }),
      });
      await load();
      setPanel(null);
      setNotice(
        updated.status === "pending"
          ? t("Value for {a} corrected and sent for review. The previous value is kept in its history.", { a: period(v) })
          : t("Value for {a} updated. The previous value is kept in its history.", { a: period(v) }),
      );
    } catch (err) {
      setFormError(errorText(err, t("Could not save the change.")));
    } finally {
      setBusy(false);
    }
  }

  async function confirmDelete(e: React.FormEvent, v: Value) {
    e.preventDefault();
    setBusy(true);
    setFormError("");
    try {
      await apiFetch(`/api/indicator-values/${v.id}/?reason=${encodeURIComponent(reason)}`, {
        method: "DELETE",
      });
      await load();
      setPanel(null);
      setNotice(t("Value for {a} deleted. It stays in the audit log with your reason.", { a: period(v) }));
    } catch (err) {
      setFormError(errorText(err, t("Could not delete the value.")));
    } finally {
      setBusy(false);
    }
  }

  function toggleDefinitionHistory() {
    const next = !showDefinitionHistory;
    setShowDefinitionHistory(next);
    if (next) {
      setDefinitionHistory(null);
      apiFetch<HistoryEntry[]>(`/api/indicators/${id}/history/`)
        .then(setDefinitionHistory)
        .catch(() => setDefinitionHistory("failed"));
    }
  }

  if (loading) return <div className="text-secondary">{t("Loading…")}</div>;
  if (loadError || !indicator)
    return (
      <div>
        <Link href="/planning/indicators" className="small">
          {t("← Indicators")}
        </Link>
        {missing ? (
          <div className="alert alert-warning mt-3" role="alert">{loadError}</div>
        ) : (
          <LoadFailed className="mt-3" text={loadError} />
        )}
      </div>
    );

  const baseline = indicator.baseline_value !== null ? Number(indicator.baseline_value) : null;
  const target = indicator.target_value !== null ? Number(indicator.target_value) : null;
  const latest = series.at(-1);
  const partner = asPartner(indicator.ministry);
  // Each reference label sits on the far side of its line from the other
  // line, so the two never overprint when they are close together.
  const baselineAbove = baseline !== null && target !== null && baseline > target;

  return (
    <div>
      <Link href="/planning/indicators" className="small">
        {t("← Indicators")}
      </Link>

      <div className="d-flex flex-wrap align-items-start justify-content-between gap-2 mt-2 mb-3">
        <div>
          <h1 className="h4 mb-1">{indicator.name}</h1>
          <div className="text-secondary small">
            {indicator.code} · {indicator.ministry_name} · {t(indicator.status_display)}
          </div>
        </div>
        <div className="d-flex flex-wrap align-items-center gap-2">
          <span className="badge bg-body-secondary text-body border" title={t("Increases when the definition, baseline or target changes")}>
            {t("Definition version")} {indicator.version}
          </span>
          {canPublish ? (
            <div className="form-check form-switch mb-0 small" title={t("Anyone can download published indicators and their checked values, without logging in")}>
              <input
                className="form-check-input"
                type="checkbox"
                role="switch"
                id="is-public"
                checked={indicator.is_public}
                onChange={() => toggle("is_public")}
              />
              <label className="form-check-label" htmlFor="is-public">
                {t("Open data")}
              </label>
            </div>
          ) : (
            indicator.is_public && (
              <span className="badge bg-body-secondary text-body border">
                <i className="bi bi-globe2 me-1" aria-hidden="true" />
                {t("Open data")}
              </span>
            )
          )}
          {mayAct(scope("indicator", "edit"), indicator.ministry, ownMinistry) && (
            <div className="form-check form-switch mb-0 small" title={t("Small groups are then hidden in public data. Units such as “people” or “students” are recognised without this.")}>
              <input
                className="form-check-input"
                type="checkbox"
                role="switch"
                id="counts-people"
                checked={indicator.hides_small_groups}
                // Recognised from the unit or breakdowns: nothing to switch off.
                disabled={indicator.hides_small_groups && !indicator.counts_people}
                onChange={() => toggle("counts_people")}
              />
              <label className="form-check-label" htmlFor="counts-people">
                {t("Hide small groups")}
              </label>
            </div>
          )}
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={downloadSheet} disabled={sheetBusy}>
            {sheetBusy ? (
              <span className="spinner-border spinner-border-sm me-1" role="status" aria-label={t("Preparing")} />
            ) : (
              <i className="bi bi-file-earmark-pdf me-1" aria-hidden="true" />
            )}
            {t("Indicator sheet")}
          </button>
        </div>
      </div>
      {topError && (
        <div className="alert alert-danger py-2 small" role="alert">
          {topError}
        </div>
      )}

      <div className="row g-3 mb-3">
        <div className="col-lg-4">
          <div className="card h-100">
            <div className="card-body">
              <dl className="row small mb-0">
                <dt className="col-5 fw-normal text-secondary">{t("Unit")}</dt>
                <dd className="col-7">{indicator.unit}</dd>
                <dt className="col-5 fw-normal text-secondary">{t("Baseline")}</dt>
                <dd className="col-7">
                  {num(indicator.baseline_value)}
                  {indicator.baseline_year ? ` (${indicator.baseline_year})` : ""}
                </dd>
                <dt className="col-5 fw-normal text-secondary">{t(targets.length ? "Final target" : "Target")}</dt>
                <dd className="col-7">
                  {num(indicator.target_value)}
                  {indicator.target_year ? ` (${indicator.target_year})` : ""}
                </dd>
                <dt className="col-5 fw-normal text-secondary">{t("Latest")}</dt>
                <dd className="col-7">
                  {latest ? `${num(String(latest.value))} (${latest.period})` : t("No values yet")}
                </dd>
                <dt className="col-5 fw-normal text-secondary">{t("Valid range")}</dt>
                <dd className="col-7">
                  {indicator.valid_min === null && indicator.valid_max === null
                    ? t("Not set")
                    : `${num(indicator.valid_min)} – ${num(indicator.valid_max)}`}
                </dd>
                <dt className="col-5 fw-normal text-secondary">{t("Direction")}</dt>
                <dd className="col-7">{t(indicator.direction_display)}</dd>
                <dt className="col-5 fw-normal text-secondary">{t("Frequency")}</dt>
                <dd className="col-7">{t(indicator.frequency_display)}</dd>
                {(indicator.goal_title || indicator.program_title) && (
                  <>
                    <dt className="col-5 fw-normal text-secondary">{t("Linked to")}</dt>
                    <dd className="col-7">{indicator.goal_title ?? indicator.program_title}</dd>
                  </>
                )}
                {indicator.formula && (
                  <>
                    <dt className="col-5 fw-normal text-secondary">{t("Formula")}</dt>
                    <dd className="col-7">{indicator.formula}</dd>
                  </>
                )}
              </dl>
              {indicator.description && <p className="small text-secondary mt-2 mb-0">{indicator.description}</p>}
            </div>
          </div>
        </div>

        <div className="col-lg-8">
          <div className="card h-100" ref={chartRef}>
            <div className="card-body">
              <div className="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-3">
                <h2 className="h6 mb-0">
                  {t("Actual values over time")}
                  <span className="visually-hidden"> — </span>
                  <span className="d-none exporting-only"> · {indicator.code} {indicator.name}</span>
                </h2>
                {series.length > 0 && (
                  <ExportButtons target={chartRef} title={t("{code} trend", { code: indicator.code })} formats={["png", "jpg"]} label={t("Chart")} />
                )}
              </div>
              {series.length === 0 ? (
                <div className="text-secondary small">{t("No total values recorded yet.")}</div>
              ) : (
                <figure className="mb-0" aria-label={t("Trend of {name}; the values are listed in the table below.", { name: indicator.name })}>
                  <ResponsiveContainer width="100%" height={240}>
                    <LineChart data={series} margin={{ top: 16, right: 16, left: 0, bottom: 0 }}>
                      <CartesianGrid vertical={false} stroke="var(--bs-border-color-translucent)" />
                      <XAxis
                        type="number"
                        dataKey="x"
                        domain={[years[0], years[years.length - 1] + 1]}
                        ticks={years.map((y) => y + 0.5)}
                        tickFormatter={(x: number) => String(Math.floor(x))}
                        tick={{ fontSize: 12, fill: "var(--bs-secondary-color)" }} tickLine={false} axisLine={{ stroke: "var(--bs-border-color)" }} />
                      <YAxis tick={{ fontSize: 12, fill: "var(--bs-secondary-color)" }} tickLine={false} axisLine={false} width="auto" tickFormatter={(v: number) => v.toLocaleString("en-US")} domain={["auto", "auto"]} />
                      <Tooltip
                        labelFormatter={(_, payload) => payload?.[0]?.payload?.period ?? ""}
                        formatter={(v) => [`${num(String(v))} ${indicator.unit}`, t("Actual")]}
                        contentStyle={{ background: "var(--bs-body-bg)", borderColor: "var(--bs-border-color)", fontSize: 12 }}
                      />
                      {baseline !== null && (
                        <ReferenceLine y={baseline} ifOverflow="extendDomain" stroke="var(--bs-secondary-color)" strokeDasharray="2 4" label={{ value: t("Baseline {a}", { a: num(indicator.baseline_value) }), position: baselineAbove ? "insideTopRight" : "insideBottomRight", fontSize: 11, fill: "var(--bs-secondary-color)" }} />
                      )}
                      {target !== null && (
                        <ReferenceLine y={target} ifOverflow="extendDomain" stroke="var(--bs-emphasis-color)" strokeDasharray="6 4" label={{ value: t("Target {a}", { a: num(indicator.target_value) }), position: baselineAbove ? "insideBottomRight" : "insideTopRight", fontSize: 11, fill: "var(--bs-emphasis-color)" }} />
                      )}
                      {targets.filter((r) => years.includes(r.year)).map((r) => (
                        <ReferenceDot key={r.id} x={r.year + 0.5} y={Number(r.value)} ifOverflow="extendDomain" r={5} fill="var(--bs-body-bg)" stroke="var(--bs-emphasis-color)" strokeDasharray="2 2" strokeWidth={2} />
                      ))}
                      <Line type="linear" dataKey="value" stroke="var(--bs-primary)" strokeWidth={2} dot={{ r: 4, strokeWidth: 2, fill: "var(--bs-body-bg)" }} activeDot={{ r: 5 }} isAnimationActive={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </figure>
              )}
              {targets.some((r) => years.includes(r.year)) && (
                <p className="small text-secondary mt-2 mb-0">{t("Dotted circles: the target of the year.")}</p>
              )}
              {notPlotted > 0 && (
                <p className="small text-secondary mt-2 mb-0">
                  <i className="bi bi-info-circle me-1" aria-hidden="true" />
                  {t("Quarterly values not in the chart, because this indicator is reported once a year: {n}. The table marks them.", { n: notPlotted })}
                </p>
              )}
            </div>
          </div>
        </div>
      </div>

      {notice && (
        <div className="alert alert-success py-2 small" role="status">
          {notice}
        </div>
      )}

      <YearlyTargets
        indicator={indicator.id}
        unit={indicator.unit}
        targets={targets}
        failed={targetsFailed}
        canEdit={mayAct(scope("indicator", "edit"), indicator.ministry, ownMinistry)}
        canDelete={mayAct(scope("indicator", "delete"), indicator.ministry, ownMinistry)}
        onChanged={() => Promise.all([load(), reloadTargets()])}
      />

      <div className="card mb-3">
        <div className="card-header bg-transparent">
          <h2 className="h6 mb-0">{t("Recorded values")}</h2>
        </div>
        {values.length === 0 ? (
          <div className="card-body text-secondary small">{t("No values recorded for this indicator.")}</div>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle mb-0">
              <thead>
                <tr>
                  <th scope="col">{t("Period")}</th>
                  <th scope="col">{t("Disaggregation")}</th>
                  <th scope="col" className="text-end">{t("c.value")} ({indicator.unit})</th>
                  <th scope="col">{t("Source")}</th>
                  <th scope="col">{t("Recorded")}</th>
                  <th scope="col" className="text-end">
                    <span className="visually-hidden">{t("Actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {values.map((v) => {
                  const open = panel?.id === v.id ? panel.kind : null;
                  return (
                    <Fragment key={v.id}>
                      <tr>
                        <td className="text-nowrap">{period(v)}</td>
                        <td className="text-secondary">{v.dimension ? `${v.dimension}: ${v.category}` : t("Total")}</td>
                        <td className="text-end fw-medium">
                          {num(v.value)}
                          {issuesOf(v).map((issue) => (
                            <span key={issue} className="d-block small fw-normal text-warning-emphasis">
                              <i className="bi bi-exclamation-triangle-fill me-1" aria-hidden="true" />
                              {issue}
                            </span>
                          ))}
                          {v.status !== "approved" && (
                            <span className="d-block small fw-normal text-warning-emphasis">
                              {v.status === "pending" ? t("Waiting for review") : t("Returned: {comment}", { comment: v.review_comment })}
                            </span>
                          )}
                        </td>
                        <td className="text-secondary text-capitalize">{v.source}</td>
                        <td className="text-secondary small text-nowrap">{when(v.created_at)}</td>
                        <td className="text-end text-nowrap">
                          {!partner && (
                            <button type="button" className="btn btn-sm btn-link" aria-expanded={open === "history"} onClick={() => openPanel({ id: v.id, kind: "history" })}>
                              {t("History")}
                            </button>
                          )}
                          {canEdit && (
                            <button type="button" className="btn btn-sm btn-link" aria-expanded={open === "edit"} onClick={() => openPanel({ id: v.id, kind: "edit" }, v)}>
                              {t("Correct")}
                            </button>
                          )}
                          {canDelete && (
                            <button type="button" className="btn btn-sm btn-link text-danger" aria-expanded={open === "delete"} onClick={() => openPanel({ id: v.id, kind: "delete" })}>
                              {t("Delete")}
                            </button>
                          )}
                        </td>
                      </tr>
                      {open && (
                        <tr>
                          <td colSpan={6} className="bg-body-tertiary">
                            {open === "history" && <HistoryList entries={history} />}
                            {open === "edit" && (
                              <form className="row g-2 align-items-end" onSubmit={(e) => saveEdit(e, v)}>
                                <div className="col-sm-3">
                                  <label className="form-label small mb-1" htmlFor={`val-${v.id}`}>
                                    {t("Corrected value")}
                                  </label>
                                  <input id={`val-${v.id}`} type="number" step="any" required className="form-control form-control-sm" value={newValue} onChange={(e) => setNewValue(e.target.value)} />
                                </div>
                                <div className="col-sm-6">
                                  <label className="form-label small mb-1" htmlFor={`why-${v.id}`}>
                                    {t("Reason for the correction")}
                                  </label>
                                  <input id={`why-${v.id}`} required maxLength={500} className="form-control form-control-sm" placeholder={t("e.g. Corrected after district re-count")} value={reason} onChange={(e) => setReason(e.target.value)} />
                                </div>
                                <div className="col-sm-3 d-flex gap-2">
                                  <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>
                                    {t("Save")}
                                  </button>
                                  <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setPanel(null)}>
                                    {t("Cancel")}
                                  </button>
                                </div>
                                {formError && <div className="col-12 text-danger small" role="alert">{formError}</div>}
                              </form>
                            )}
                            {open === "delete" && (
                              <form className="row g-2 align-items-end" onSubmit={(e) => confirmDelete(e, v)}>
                                <div className="col-sm-9">
                                  <label className="form-label small mb-1" htmlFor={`del-${v.id}`}>
                                    {t("Why delete the value {value} of {period}?", { value: num(v.value), period: period(v) })}
                                  </label>
                                  <input id={`del-${v.id}`} required maxLength={500} className="form-control form-control-sm" placeholder={t("e.g. Entered twice")} value={reason} onChange={(e) => setReason(e.target.value)} />
                                </div>
                                <div className="col-sm-3 d-flex gap-2">
                                  <button type="submit" className="btn btn-sm btn-danger" disabled={busy}>
                                    {t("Delete value")}
                                  </button>
                                  <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setPanel(null)}>
                                    {t("Cancel")}
                                  </button>
                                </div>
                                {formError && <div className="col-12 text-danger small" role="alert">{formError}</div>}
                              </form>
                            )}
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header bg-transparent d-flex justify-content-between align-items-center">
          <h2 className="h6 mb-0">{t("Definition history")}</h2>
          {!partner && (
            <button type="button" className="btn btn-sm btn-link" aria-expanded={showDefinitionHistory} onClick={toggleDefinitionHistory}>
              {showDefinitionHistory ? t("Hide") : t("Show")}
            </button>
          )}
        </div>
        {showDefinitionHistory && (
          <div className="card-body">
            <HistoryList entries={definitionHistory} />
          </div>
        )}
      </div>
    </div>
  );
}
