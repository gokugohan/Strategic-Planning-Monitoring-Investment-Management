"use client";

import { useState } from "react";

import { apiFetch } from "@/lib/api";
import { day, MILESTONE_STATUSES, type Milestone } from "@/lib/goals";
import { errorText } from "@/lib/programmes";
import { useAsk } from "@/lib/ask";
import { useI18n } from "@/lib/i18n";

interface Option {
  id: number;
  name: string;
}

interface Props {
  goalId: number;
  leadName: string;
  milestones: Milestone[];
  ministries: Option[];
  canCreate: boolean;
  canEdit: boolean;
  canDelete: boolean;
  onChanged: (message: string) => Promise<void>;
}

const EMPTY = { title: "", description: "", due_date: "", responsible: "" };

function StatusCell({ m }: { m: Milestone }) {
  const { t } = useI18n();
  if (m.status === "completed")
    return (
      <span className="text-success-emphasis">
        <i className="bi bi-check-circle-fill me-1" aria-hidden="true" />
        {t("Done")} {day(m.completed_on)}
      </span>
    );
  if (m.status === "cancelled")
    return (
      <span className="text-secondary">
        <i className="bi bi-slash-circle me-1" aria-hidden="true" />
        {t("Cancelled")}
      </span>
    );
  if (m.overdue)
    return (
      <span className="text-danger-emphasis">
        <i className="bi bi-x-octagon-fill me-1" aria-hidden="true" />
        {t("Overdue")}
      </span>
    );
  return (
    <span className="text-secondary">
      <i className={`bi ${m.status === "in_progress" ? "bi-play-circle" : "bi-circle"} me-1`} aria-hidden="true" />
      {t(m.status_display)}
    </span>
  );
}

/** Dated steps toward the goal, each with the institution responsible. */
export function MilestonesCard({ goalId, leadName, milestones, ministries, canCreate, canEdit, canDelete, onChanged }: Props) {
  const { t } = useI18n();
  const { ask } = useAsk();
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function open(m?: Milestone) {
    setError("");
    if (!m) {
      setForm(EMPTY);
      setEditing(editing === "new" ? null : "new");
      return;
    }
    setForm({ title: m.title, description: m.description, due_date: m.due_date, responsible: m.responsible ? String(m.responsible) : "" });
    setEditing(editing === m.id ? null : m.id);
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const body = { ...form, responsible: form.responsible ? Number(form.responsible) : null, goal: goalId };
    try {
      if (editing === "new") await apiFetch("/api/goal-milestones/", { method: "POST", body: JSON.stringify(body) });
      else await apiFetch(`/api/goal-milestones/${editing}/`, { method: "PATCH", body: JSON.stringify(body) });
      setEditing(null);
      await onChanged(editing === "new" ? t("Milestone \"{title}\" added.", { title: form.title }) : t("Milestone \"{title}\" saved.", { title: form.title }));
    } catch (err) {
      setError(errorText(err, t("Could not save the milestone.")));
    } finally {
      setBusy(false);
    }
  }

  async function setStatus(m: Milestone, status: string) {
    setError("");
    try {
      await apiFetch(`/api/goal-milestones/${m.id}/`, { method: "PATCH", body: JSON.stringify({ status }) });
      await onChanged(t("Milestone \"{title}\" is now {b}.", { title: m.title, b: t(MILESTONE_STATUSES.find((s) => s.value === status)?.label ?? status) }));
    } catch (err) {
      setError(errorText(err, t("Could not update the milestone.")));
    }
  }

  async function remove(m: Milestone) {
    if (!(await ask({ title: t("Delete the milestone \"{title}\"?", { title: m.title }), action: t("c.delete"), danger: true }))) return;
    try {
      await apiFetch(`/api/goal-milestones/${m.id}/`, { method: "DELETE" });
      await onChanged(t("Milestone \"{title}\" deleted.", { title: m.title }));
    } catch (err) {
      setError(errorText(err, t("Could not delete the milestone.")));
    }
  }

  const formRow = (
    <form className="row g-2 align-items-end" onSubmit={save}>
      <div className="col-md-5">
        <label className="form-label small mb-1" htmlFor="gm-title">{t("Milestone")}</label>
        <input id="gm-title" required maxLength={255} className="form-control form-control-sm" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
      </div>
      <div className="col-md-3">
        <label className="form-label small mb-1" htmlFor="gm-resp">{t("Responsible")}</label>
        <select id="gm-resp" className="form-select form-select-sm" value={form.responsible} onChange={(e) => setForm({ ...form, responsible: e.target.value })}>
          <option value="">{leadName} {t("(lead)")}</option>
          {ministries.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
        </select>
      </div>
      <div className="col-md-2">
        <label className="form-label small mb-1" htmlFor="gm-due">{t("Due")}</label>
        <input id="gm-due" type="date" required className="form-control form-control-sm" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} />
      </div>
      <div className="col-md-2 d-flex gap-1">
        <button className="btn btn-sm btn-primary flex-grow-1" disabled={busy}>{editing === "new" ? t("Add") : t("Save")}</button>
        <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setEditing(null)}>{t("Cancel")}</button>
      </div>
      <div className="col-12">
        <label className="form-label small mb-1" htmlFor="gm-desc">{t("What it involves (optional)")}</label>
        <textarea id="gm-desc" rows={2} className="form-control form-control-sm" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
      </div>
    </form>
  );

  return (
    <div className="card mb-3">
      <div className="card-header bg-transparent d-flex justify-content-between align-items-center">
        <h2 className="h6 mb-0">{t("Milestones")}</h2>
        {canCreate && (
          <button type="button" className="btn btn-sm btn-outline-primary" aria-expanded={editing === "new"} onClick={() => open()} data-export-ignore>
            {editing === "new" ? t("Cancel") : t("Add milestone")}
          </button>
        )}
      </div>
      {editing === "new" && <div className="card-body border-bottom">{formRow}</div>}
      {error && <div className="card-body py-2 text-danger small" role="alert">{error}</div>}
      {milestones.length === 0 ? (
        <div className="card-body text-secondary small">{t("No milestones yet.")}</div>
      ) : (
        <div className="table-responsive">
          <table className="table align-middle mb-0 small">
            <thead>
              <tr>
                <th scope="col">{t("Milestone")}</th>
                <th scope="col">{t("Responsible")}</th>
                <th scope="col">{t("Due")}</th>
                <th scope="col">{t("Status")}</th>
                <th scope="col" className="text-end" data-export-ignore>
                  <span className="visually-hidden">{t("Actions")}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {milestones.map((m) =>
                editing === m.id ? (
                  <tr key={m.id}>
                    <td colSpan={5}>{formRow}</td>
                  </tr>
                ) : (
                  <tr key={m.id}>
                    <td>
                      <div className="fw-medium">{m.title}</div>
                      {m.description && <div className="text-secondary">{m.description}</div>}
                    </td>
                    <td>{m.responsible_name}</td>
                    <td className="text-nowrap">{day(m.due_date)}</td>
                    <td className="text-nowrap">
                      {canEdit && m.status !== "completed" && m.status !== "cancelled" ? (
                        <>
                          <label className="visually-hidden" htmlFor={`gm-status-${m.id}`}>{t("Status of")} {m.title}</label>
                          <select
                            id={`gm-status-${m.id}`}
                            className="form-select form-select-sm w-auto d-inline-block"
                            value={m.status}
                            onChange={(e) => setStatus(m, e.target.value)}
                            data-export-ignore
                          >
                            {MILESTONE_STATUSES.map((s) => <option key={s.value} value={s.value}>{t(s.label)}</option>)}
                          </select>
                          {m.overdue && (
                            <span className="text-danger-emphasis ms-2">
                              <i className="bi bi-x-octagon-fill me-1" aria-hidden="true" />
                              {t("Overdue")}
                            </span>
                          )}
                          <span className="d-none exporting-only"><StatusCell m={m} /></span>
                        </>
                      ) : (
                        <StatusCell m={m} />
                      )}
                    </td>
                    <td className="text-end text-nowrap" data-export-ignore>
                      {canEdit && m.status === "completed" && (
                        <button type="button" className="btn btn-sm btn-link" onClick={() => setStatus(m, "in_progress")}>{t("Reopen")}</button>
                      )}
                      {canEdit && (
                        <button type="button" className="btn btn-sm btn-link" onClick={() => open(m)}>{t("Edit")}</button>
                      )}
                      {canDelete && (
                        <button type="button" className="btn btn-sm btn-link text-danger" onClick={() => remove(m)}>{t("Delete")}</button>
                      )}
                    </td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
