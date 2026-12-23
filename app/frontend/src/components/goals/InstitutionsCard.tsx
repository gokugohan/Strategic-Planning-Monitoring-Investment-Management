"use client";

import { useState } from "react";

import { apiFetch } from "@/lib/api";
import type { Goal } from "@/lib/goals";
import { errorText } from "@/lib/programmes";
import { useI18n } from "@/lib/i18n";

interface Props {
  goal: Goal;
  ministries: { id: number; name: string }[];
  canEdit: boolean;
  onChanged: (message: string) => Promise<void>;
}

/** Lead ministry, the ministries that share the work, and outside partners. */
export function InstitutionsCard({ goal, ministries, canEdit, onChanged }: Props) {
  const { t } = useI18n();
  const [editing, setEditing] = useState(false);
  const [chosen, setChosen] = useState<number[]>(goal.supporting_ministries);
  const [others, setOthers] = useState(goal.other_institutions);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function toggle(id: number) {
    setChosen((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id]));
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiFetch(`/api/strategic-goals/${goal.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ supporting_ministries: chosen, other_institutions: others }),
      });
      setEditing(false);
      await onChanged(t("Responsible institutions saved."));
    } catch (err) {
      setError(errorText(err, t("Could not save the institutions.")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card mb-3">
      <div className="card-header bg-transparent d-flex justify-content-between align-items-center">
        <h2 className="h6 mb-0">{t("Responsible institutions")}</h2>
        {canEdit && !editing && (
          <button
            type="button"
            className="btn btn-sm btn-link p-0"
            data-export-ignore
            onClick={() => {
              setChosen(goal.supporting_ministries);
              setOthers(goal.other_institutions);
              setEditing(true);
            }}
          >
            {t("Edit")}
          </button>
        )}
      </div>
      {editing ? (
        <form className="card-body small" onSubmit={save}>
          <fieldset className="mb-2">
            <legend className="form-label small fw-medium mb-1">{t("Supporting ministries")}</legend>
            <div style={{ maxHeight: 220, overflowY: "auto" }} className="border rounded p-2">
              {ministries
                .filter((m) => m.id !== goal.ministry)
                .map((m) => (
                  <div key={m.id} className="form-check">
                    <input className="form-check-input" type="checkbox" id={`sup-${m.id}`} checked={chosen.includes(m.id)} onChange={() => toggle(m.id)} />
                    <label className="form-check-label" htmlFor={`sup-${m.id}`}>{m.name}</label>
                  </div>
                ))}
            </div>
          </fieldset>
          <label className="form-label small fw-medium mb-1" htmlFor="other-inst">{t("Other partners")}</label>
          <input id="other-inst" maxLength={512} className="form-control form-control-sm mb-2" placeholder={t("e.g. agencies, development partners")} value={others} onChange={(e) => setOthers(e.target.value)} />
          {error && <div className="text-danger mb-2" role="alert">{error}</div>}
          <div className="d-flex gap-2">
            <button className="btn btn-sm btn-primary" disabled={busy}>{t("Save")}</button>
            <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setEditing(false)}>{t("Cancel")}</button>
          </div>
        </form>
      ) : (
        <dl className="card-body small mb-0">
          <dt className="fw-normal text-secondary">{t("Lead")}</dt>
          <dd className="fw-medium">{goal.ministry_name}</dd>
          <dt className="fw-normal text-secondary">{t("Supporting")}</dt>
          <dd>
            {goal.supporting_ministry_names.length ? (
              <ul className="list-unstyled mb-0">
                {goal.supporting_ministry_names.map((n) => <li key={n}>{n}</li>)}
              </ul>
            ) : (
              <span className="text-secondary">{t("None")}</span>
            )}
          </dd>
          <dt className="fw-normal text-secondary">{t("Other partners")}</dt>
          <dd className="mb-0">{goal.other_institutions || <span className="text-secondary">{t("None")}</span>}</dd>
        </dl>
      )}
    </div>
  );
}
