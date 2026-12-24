"use client";

import { useState } from "react";

import { PlanStatusChip } from "@/components/goals/PlanStatusChip";
import { apiFetch } from "@/lib/api";
import { day, todayIso, UPDATE_STATUSES, type ProgressUpdate } from "@/lib/goals";
import { errorText } from "@/lib/programmes";
import { useAsk } from "@/lib/ask";
import { useI18n } from "@/lib/i18n";

interface Props {
  goalId: number;
  updates: ProgressUpdate[];
  canCreate: boolean;
  canDelete: boolean;
  onChanged: (message: string) => Promise<void>;
}

/** Dated statements of where the goal stands; the newest sets the goal's status. */
export function UpdatesCard({ goalId, updates, canCreate, canDelete, onChanged }: Props) {
  const { t } = useI18n();
  const { ask } = useAsk();
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState({ report_date: todayIso(), status: "on_track", summary: "", challenges: "", next_steps: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiFetch("/api/goal-updates/", { method: "POST", body: JSON.stringify({ ...form, goal: goalId }) });
      setAdding(false);
      setForm({ report_date: todayIso(), status: form.status, summary: "", challenges: "", next_steps: "" });
      await onChanged(t("Progress update recorded. The goal's status follows the newest update."));
    } catch (err) {
      setError(errorText(err, t("Could not save the progress update.")));
    } finally {
      setBusy(false);
    }
  }

  async function remove(u: ProgressUpdate) {
    if (!(await ask({ title: t("Delete the progress update of {a}?", { a: day(u.report_date) }), action: t("c.delete"), danger: true }))) return;
    try {
      await apiFetch(`/api/goal-updates/${u.id}/`, { method: "DELETE" });
      await onChanged(t("Progress update deleted."));
    } catch (err) {
      setError(errorText(err, t("Could not delete the progress update.")));
    }
  }

  return (
    <div className="card mb-3">
      <div className="card-header bg-transparent d-flex justify-content-between align-items-center">
        <h2 className="h6 mb-0">{t("Progress updates")}</h2>
        {canCreate && (
          <button type="button" className="btn btn-sm btn-outline-primary" aria-expanded={adding} onClick={() => { setAdding(!adding); setError(""); }} data-export-ignore>
            {adding ? t("Cancel") : t("Add update")}
          </button>
        )}
      </div>
      {adding && (
        <form className="card-body border-bottom row g-2" onSubmit={add}>
          <div className="col-sm-6 col-md-3">
            <label className="form-label small mb-1" htmlFor="gu-date">{t("Date")}</label>
            <input id="gu-date" type="date" required max={todayIso()} className="form-control form-control-sm" value={form.report_date} onChange={(e) => setForm({ ...form, report_date: e.target.value })} />
          </div>
          <div className="col-sm-6 col-md-3">
            <label className="form-label small mb-1" htmlFor="gu-status">{t("Where the goal stands")}</label>
            <select id="gu-status" className="form-select form-select-sm" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
              {UPDATE_STATUSES.map((s) => <option key={s.value} value={s.value}>{t(s.label)}</option>)}
            </select>
          </div>
          <div className="col-12">
            <label className="form-label small mb-1" htmlFor="gu-summary">{t("Progress since the last update")}</label>
            <textarea id="gu-summary" required rows={3} className="form-control form-control-sm" value={form.summary} onChange={(e) => setForm({ ...form, summary: e.target.value })} />
          </div>
          <div className="col-md-6">
            <label className="form-label small mb-1" htmlFor="gu-challenges">{t("Challenges (optional)")}</label>
            <textarea id="gu-challenges" rows={2} className="form-control form-control-sm" value={form.challenges} onChange={(e) => setForm({ ...form, challenges: e.target.value })} />
          </div>
          <div className="col-md-6">
            <label className="form-label small mb-1" htmlFor="gu-next">{t("Next steps (optional)")}</label>
            <textarea id="gu-next" rows={2} className="form-control form-control-sm" value={form.next_steps} onChange={(e) => setForm({ ...form, next_steps: e.target.value })} />
          </div>
          <div className="col-12">
            <button className="btn btn-sm btn-primary" disabled={busy}>{t("Save update")}</button>
          </div>
        </form>
      )}
      {error && <div className="card-body py-2 text-danger small" role="alert">{error}</div>}
      {updates.length === 0 ? (
        <div className="card-body text-secondary small">{t("No progress updates yet.")}</div>
      ) : (
        <ol className="list-group list-group-flush">
          {updates.map((u, i) => (
            <li key={u.id} className="list-group-item bg-transparent small">
              <div className="d-flex flex-wrap justify-content-between gap-2 mb-1">
                <span>
                  <span className="fw-semibold">{day(u.report_date)}</span>
                  <span className="mx-2"><PlanStatusChip status={u.status} label={t(u.status_display)} /></span>
                  {i === 0 && <span className="badge text-bg-light border">{t("Latest")}</span>}
                </span>
                <span className="text-secondary">
                  {u.recorded_by_name}
                  {canDelete && (
                    <button type="button" className="btn btn-sm btn-link text-danger py-0" onClick={() => remove(u)} data-export-ignore>{t("Delete")}</button>
                  )}
                </span>
              </div>
              <p className="mb-1" style={{ whiteSpace: "pre-line" }}>{u.summary}</p>
              {u.challenges && (
                <p className="mb-1" style={{ whiteSpace: "pre-line" }}>
                  <span className="fw-medium">{t("Challenges:")} </span>{u.challenges}
                </p>
              )}
              {u.next_steps && (
                <p className="mb-0" style={{ whiteSpace: "pre-line" }}>
                  <span className="fw-medium">{t("Next steps:")} </span>{u.next_steps}
                </p>
              )}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
