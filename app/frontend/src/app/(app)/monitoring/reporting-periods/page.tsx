"use client";

/*
 * Reporting periods (TOR, Data management). Administrators open periods, choose
 * which checks apply to each ministry, lock the data and grant temporary
 * access. Ministries see their own completeness and timeliness, what is still
 * missing, and can ask for access to a locked period.
 */

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ProgressBar } from "@/components/projects/ProjectBits";
import { ApiError, apiFetch, type Paginated } from "@/lib/api";
import { useCan } from "@/lib/permissions";
import { day, todayIso } from "@/lib/projects";
import { useI18n } from "@/lib/i18n";

interface Period {
  id: number;
  label: string;
  due_date: string;
  is_locked: boolean;
}

interface Row {
  ministry: number;
  ministry_name: string;
  due_date: string;
  extended: boolean;
  completeness_enabled: boolean;
  timeliness_enabled: boolean;
  expected: number;
  submitted: number;
  on_time: number;
  completeness: number | null;
  timeliness: number | null;
  missing: { id: number; code: string; name: string }[];
  overdue: boolean;
  can_edit: boolean;
  grant: { reason: string; expires_on: string } | null;
}

type Panel = { ministry: number; kind: "missing" | "due" | "grant" } | null;

function errorText(err: unknown): string {
  if (err instanceof ApiError && err.data && typeof err.data === "object") {
    const text = Object.values(err.data as Record<string, unknown>)
      .flat()
      .filter((m) => typeof m === "string")
      .join(" ");
    if (text) return text;
  }
  return "Something went wrong. Please try again.";
}

export default function ReportingPeriodsPage() {
  const { t } = useI18n();
  const { can, scope, ownMinistry } = useCan();
  const isAdmin = can("reporting_period", "edit");
  const enters = scope("indicator_value", "edit") === "ministry" && ownMinistry !== null;

  const [periods, setPeriods] = useState<Period[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [rows, setRows] = useState<Row[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ year: String(new Date().getFullYear()), quarter: "", due_date: "" });
  const [unlocking, setUnlocking] = useState(false);
  const [requesting, setRequesting] = useState(false);
  const [reason, setReason] = useState("");
  const [date, setDate] = useState("");
  const [panel, setPanel] = useState<Panel>(null);

  const period = periods.find((p) => p.id === selected) ?? null;

  const loadPeriods = useCallback(async () => {
    const d = await apiFetch<Paginated<Period>>("/api/reporting-periods/?page_size=1000");
    setPeriods(d.results);
    return d.results;
  }, []);

  const loadRows = useCallback(
    (id: number) => apiFetch<Row[]>(`/api/reporting-periods/${id}/status/`),
    [],
  );

  useEffect(() => {
    loadPeriods()
      .then((list) => setSelected(list[0]?.id ?? null))
      .catch((e) => setError(errorText(e)))
      .finally(() => setLoading(false));
  }, [loadPeriods]);

  useEffect(() => {
    if (selected === null) return;
    let current = true; // ignore a slow answer for a period no longer selected
    setRows(null);
    loadRows(selected)
      .then((r) => current && setRows(r))
      .catch((e) => current && setError(errorText(e)));
    return () => {
      current = false;
    };
  }, [selected, loadRows]);

  function closeForms() {
    setPanel(null);
    setUnlocking(false);
    setRequesting(false);
    setCreating(false);
    setReason("");
    setDate("");
    setError("");
  }

  function openPanel(next: NonNullable<Panel>, initialDate = "") {
    const same = panel?.ministry === next.ministry && panel.kind === next.kind;
    closeForms();
    setNotice("");
    if (!same) {
      setPanel(next);
      setDate(initialDate);
    }
  }

  /** Run one change, then show the refreshed state. */
  async function act(path: string, body: object, message: string) {
    if (selected === null) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await apiFetch(`/api/reporting-periods/${selected}/${path}/`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      closeForms();
      await loadPeriods();
      setRows(await loadRows(selected));
      setNotice(message);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const p = await apiFetch<Period>("/api/reporting-periods/", {
        method: "POST",
        body: JSON.stringify({
          year: Number(form.year),
          quarter: form.quarter ? Number(form.quarter) : null,
          due_date: form.due_date,
        }),
      });
      closeForms();
      await loadPeriods();
      setSelected(p.id);
      setNotice(t("{label} opened. The data providers of the reporting ministries have been notified.", { label: p.label }));
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  const cancel = (
    <button type="button" className="btn btn-sm btn-outline-secondary" onClick={closeForms}>
      {t("Cancel")}
    </button>
  );
  const reasonField = (id: string, label: string) => (
    <div className="flex-grow-1">
      <label className="form-label small mb-1" htmlFor={id}>
        {t(label)}
      </label>
      <input
        id={id}
        required
        maxLength={500}
        className="form-control form-control-sm"
        value={reason}
        onChange={(e) => setReason(e.target.value)}
      />
    </div>
  );

  return (
    <div>
      <div className="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-3">
        <div>
          <h1 className="h4 mb-1">{t("Reporting periods")}</h1>
          <p className="text-secondary small mb-0">
            {isAdmin
              ? t("Request data, follow completeness and timeliness by ministry, and lock the data once it is final.")
              : t("What your ministry still has to report, and by when.")}
          </p>
        </div>
        {isAdmin && (
          <button
            type="button"
            className="btn btn-sm btn-primary"
            aria-expanded={creating}
            onClick={() => {
              const open = !creating;
              closeForms();
              setNotice("");
              setCreating(open);
            }}
          >
            {creating ? t("Cancel") : t("Open a period")}
          </button>
        )}
      </div>

      {error && <div className="alert alert-danger py-2 small" role="alert">{error}</div>}
      {notice && <div className="alert alert-success py-2 small" role="status">{notice}</div>}

      {creating && (
        <form className="card card-body mb-3" onSubmit={create}>
          <div className="row g-2 align-items-end">
            <div className="col-6 col-md-2">
              <label className="form-label small mb-1" htmlFor="p-year">{t("Year")}</label>
              <input id="p-year" type="number" min={2000} max={2100} required className="form-control form-control-sm" value={form.year} onChange={(e) => setForm({ ...form, year: e.target.value })} />
            </div>
            <div className="col-6 col-md-3">
              <label className="form-label small mb-1" htmlFor="p-quarter">{t("Period")}</label>
              <select id="p-quarter" className="form-select form-select-sm" value={form.quarter} onChange={(e) => setForm({ ...form, quarter: e.target.value })}>
                <option value="">{t("Whole year (annual indicators)")}</option>
                {[1, 2, 3, 4].map((q) => (
                  <option key={q} value={q}>{t("Quarter")} {q}</option>
                ))}
              </select>
            </div>
            <div className="col-6 col-md-3">
              <label className="form-label small mb-1" htmlFor="p-due">{t("Data due by")}</label>
              <input id="p-due" type="date" required className="form-control form-control-sm" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} />
            </div>
            <div className="col-6 col-md-4">
              <button className="btn btn-sm btn-primary" disabled={busy}>{t("Open and notify providers")}</button>
            </div>
          </div>
        </form>
      )}

      {loading ? (
        <div className="text-secondary">{t("Loading…")}</div>
      ) : !period ? (
        <div className="card card-body text-secondary small">
          {t("No reporting period has been opened yet.")}
        </div>
      ) : (
        <div className="card">
          <div className="card-header bg-transparent d-flex flex-wrap align-items-center gap-3">
            <div>
              <label className="visually-hidden" htmlFor="p-select">{t("Reporting period")}</label>
              <select
                id="p-select"
                className="form-select form-select-sm fw-semibold"
                value={period.id}
                onChange={(e) => {
                  closeForms();
                  setNotice("");
                  setSelected(Number(e.target.value));
                }}
              >
                {periods.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.label}{p.is_locked ? ` (${t("Locked").toLowerCase()})` : ""}
                  </option>
                ))}
              </select>
            </div>
            <span className="small text-secondary">{t("Due")} {day(period.due_date)}</span>
            <span className="small">
              <i className={`bi ${period.is_locked ? "bi-lock-fill" : "bi-unlock"} me-1`} aria-hidden="true" />
              {period.is_locked ? t("Locked") : t("Open for data entry")}
            </span>
            {isAdmin && (
              <button
                type="button"
                className="btn btn-sm btn-outline-primary ms-auto"
                disabled={busy}
                onClick={() => {
                  if (!period.is_locked) {
                    void act("lock", {}, t("{label} locked. Ministries can no longer change its data.", { label: period.label }));
                    return;
                  }
                  const open = !unlocking;
                  closeForms();
                  setNotice("");
                  setUnlocking(open);
                }}
              >
                {period.is_locked ? t("Unlock…") : t("Lock data")}
              </button>
            )}
            {!isAdmin && enters && rows?.[0] && !rows[0].can_edit && (
              <button
                type="button"
                className="btn btn-sm btn-outline-primary ms-auto"
                onClick={() => {
                  const open = !requesting;
                  closeForms();
                  setNotice("");
                  setRequesting(open);
                }}
              >
                {t("Request access…")}
              </button>
            )}
          </div>

          {unlocking && (
            <form
              className="card-body border-bottom d-flex flex-wrap gap-2 align-items-end"
              onSubmit={(e) => {
                e.preventDefault();
                void act("unlock", { reason }, t("{label} unlocked for all ministries.", { label: period.label }));
              }}
            >
              {reasonField("p-unlock", t("Why unlock it for every ministry? (To let in just one, use Grant access below.)"))}
              <button className="btn btn-sm btn-primary" disabled={busy}>{t("Unlock")}</button>
              {cancel}
            </form>
          )}
          {requesting && (
            <form
              className="card-body border-bottom d-flex flex-wrap gap-2 align-items-end"
              onSubmit={(e) => {
                e.preventDefault();
                void act("request-access", { reason }, t("Request sent to the administrators."));
              }}
            >
              {reasonField("p-request", t("What needs to change, and why?"))}
              <button className="btn btn-sm btn-primary" disabled={busy}>{t("Send request")}</button>
              {cancel}
            </form>
          )}

          {rows === null ? (
            <div className="card-body text-secondary small">{t("Loading…")}</div>
          ) : rows.length === 0 ? (
            <div className="card-body text-secondary small">{t("No indicators are due in this period.")}</div>
          ) : (
            <ul className="list-group list-group-flush">
              {rows.map((r) => {
                const open = panel?.ministry === r.ministry ? panel.kind : null;
                return (
                  <li key={r.ministry} className="list-group-item bg-transparent py-3">
                    <div className="row g-3 align-items-start">
                      <div className="col-md-4">
                        <div className="fw-medium">{r.ministry_name}</div>
                        <div className="small text-secondary">
                          {t("Due")} {day(r.due_date)}{r.extended ? " (own date)" : ""}
                        </div>
                        {r.overdue && (
                          <div className="small text-danger-emphasis">
                            <i className="bi bi-exclamation-triangle-fill me-1" aria-hidden="true" />
                            {t("Overdue")}
                          </div>
                        )}
                        {r.grant && (
                          <div className="small text-warning-emphasis">
                            <i className="bi bi-key-fill me-1" aria-hidden="true" />
                            {t("Can edit until")} {day(r.grant.expires_on)}: {r.grant.reason}
                          </div>
                        )}
                      </div>
                      <div className="col-6 col-md-4">
                        {r.completeness_enabled ? (
                          <ProgressBar label={t("Complete: {submitted} of {expected}", { submitted: r.submitted, expected: r.expected })} value={r.completeness} />
                        ) : (
                          <div className="small text-secondary">{t("Completeness not tracked")}</div>
                        )}
                        {r.missing.length > 0 && (
                          <button type="button" className="btn btn-sm btn-link p-0" aria-expanded={open === "missing"} onClick={() => openPanel({ ministry: r.ministry, kind: "missing" })}>
                            {t("{n} missing", { n: r.missing.length })}
                          </button>
                        )}
                      </div>
                      <div className="col-6 col-md-4">
                        {r.timeliness_enabled ? (
                          <ProgressBar label={t("On time: {on_time} of {expected}", { on_time: r.on_time, expected: r.expected })} value={r.timeliness} />
                        ) : (
                          <div className="small text-secondary">{t("Timeliness not tracked")}</div>
                        )}
                      </div>
                    </div>

                    {isAdmin && (
                      <div className="d-flex flex-wrap gap-3 align-items-center small mt-2">
                        {(["completeness", "timeliness"] as const).map((check) => (
                          <div key={check} className="form-check form-switch mb-0">
                            <input
                              id={`${check}-${r.ministry}`}
                              type="checkbox"
                              role="switch"
                              className="form-check-input"
                              disabled={busy}
                              checked={r[`${check}_enabled`]}
                              onChange={(e) =>
                                act(
                                  "ministry-rule",
                                  { ministry: r.ministry, [check]: e.target.checked },
                                  t("c.saved"),
                                )
                              }
                            />
                            <label className="form-check-label" htmlFor={`${check}-${r.ministry}`}>
                              {t(check === "completeness" ? "Follow completeness" : "Follow timeliness")}
                            </label>
                          </div>
                        ))}
                        <button type="button" className="btn btn-sm btn-link p-0" aria-expanded={open === "due"} onClick={() => openPanel({ ministry: r.ministry, kind: "due" }, r.due_date)}>
                          {t("Change due date")}
                        </button>
                        {period.is_locked &&
                          (r.grant ? (
                            <button type="button" className="btn btn-sm btn-link p-0 text-danger" disabled={busy} onClick={() => act("revoke", { ministry: r.ministry }, t("Access withdrawn from {ministry_name}.", { ministry_name: r.ministry_name }))}>
                              {t("Withdraw access")}
                            </button>
                          ) : (
                            <button type="button" className="btn btn-sm btn-link p-0" aria-expanded={open === "grant"} onClick={() => openPanel({ ministry: r.ministry, kind: "grant" })}>
                              {t("Grant access")}
                            </button>
                          ))}
                      </div>
                    )}

                    {open === "missing" && (
                      <ul className="small mt-2 mb-0">
                        {r.missing.map((m) => (
                          <li key={m.id}>
                            <Link href={`/planning/indicators/${m.id}`}>{m.name}</Link>{" "}
                            <span className="text-secondary">{m.code}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                    {(open === "due" || open === "grant") && (
                      <form
                        className="d-flex flex-wrap gap-2 align-items-end mt-2"
                        onSubmit={(e) => {
                          e.preventDefault();
                          void (open === "due"
                            ? act("ministry-rule", { ministry: r.ministry, due_date: date }, t("Due date for {ministry_name} set to {b}.", { ministry_name: r.ministry_name, b: day(date) }))
                            : act("grant", { ministry: r.ministry, reason, expires_on: date }, t("{ministry_name} can edit until {b}.", { ministry_name: r.ministry_name, b: day(date) })));
                        }}
                      >
                        <div>
                          <label className="form-label small mb-1" htmlFor={`date-${r.ministry}`}>
                            {open === "due" ? t("Due date for this ministry") : t("Last day of access")}
                          </label>
                          <input id={`date-${r.ministry}`} type="date" required min={open === "grant" ? todayIso() : undefined} className="form-control form-control-sm" value={date} onChange={(e) => setDate(e.target.value)} />
                        </div>
                        {open === "grant" && reasonField(`why-${r.ministry}`, t("Reason"))}
                        <button className="btn btn-sm btn-primary" disabled={busy}>
                          {open === "due" ? t("Save") : t("Grant access")}
                        </button>
                        {cancel}
                      </form>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
