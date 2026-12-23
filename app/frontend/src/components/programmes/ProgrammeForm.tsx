"use client";

import { useEffect, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";
import { useCan } from "@/lib/permissions";
import { errorText, PROGRAMME_STATUSES, type Programme } from "@/lib/programmes";
import { useI18n } from "@/lib/i18n";

interface Option {
  id: number;
  name?: string;
  title?: string;
}

/** Create a programme, or edit one when `programme` is given. */
export function ProgrammeForm({
  programme,
  onSaved,
  onCancel,
}: {
  programme?: Programme;
  onSaved: (message: string) => void;
  onCancel: () => void;
}) {
  const { t } = useI18n();
  const { can, ministryChoices, ownMinistry } = useCan();
  const [ministries, setMinistries] = useState<Option[]>([]);
  const [objectives, setObjectives] = useState<Option[]>([]);
  const [form, setForm] = useState({
    title: programme?.title ?? "",
    ministry: String(programme?.ministry ?? ownMinistry ?? ""),
    objective: String(programme?.objective ?? ""),
    status: programme?.status ?? "draft",
    target_year: String(programme?.target_year ?? ""),
    budget_ceiling: programme?.budget_ceiling ?? "",
    description: programme?.description ?? "",
  });
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState("");
  const key = programme ? `programme-${programme.id}` : "programme-new";

  useEffect(() => {
    Promise.all([
      apiFetch<Paginated<Option>>("/api/ministries/?page_size=1000"),
      apiFetch<Paginated<Option>>("/api/objectives/?page_size=1000"),
    ])
      .then(([m, o]) => {
        setMinistries(m.results);
        setObjectives(o.results);
        setReady(true);
      })
      .catch(() => setError(t("Could not load ministries and objectives.")));
  }, []);

  const field = (name: keyof typeof form) => ({
    id: `${key}-${name}`,
    value: form[name],
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
      setForm((f) => ({ ...f, [name]: e.target.value })),
  });

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiFetch(programme ? `/api/programs/${programme.id}/` : "/api/programs/", {
        method: programme ? "PATCH" : "POST",
        body: JSON.stringify({
          title: form.title,
          ministry: Number(form.ministry),
          objective: form.objective ? Number(form.objective) : null,
          status: form.status,
          target_year: form.target_year ? Number(form.target_year) : null,
          budget_ceiling: form.budget_ceiling || null,
          description: form.description,
        }),
      });
      onSaved(t("“{title}” saved.", { title: form.title }));
    } catch (err) {
      setError(errorText(err, t("Could not save the programme.")));
      setBusy(false);
    }
  }

  async function remove() {
    if (!programme) return;
    setBusy(true);
    setError("");
    try {
      await apiFetch(`/api/programs/${programme.id}/`, { method: "DELETE" });
      onSaved(t("“{title}” deleted. Its indicators and budget lines were kept.", { title: programme.title }));
    } catch (err) {
      setError(errorText(err, t("Could not delete the programme.")));
      setBusy(false);
    }
  }

  return (
    <form
      onSubmit={save}
      className="border rounded p-3 mb-3"
      aria-label={programme ? t("Edit programme") : t("New programme")}
    >
      {error && (
        <div className="alert alert-danger py-2 small" role="alert">
          {error}
        </div>
      )}
      <div className="row g-3">
        <div className="col-md-6">
          <label className="form-label" htmlFor={`${key}-title`}>{t("Title")}</label>
          <input className="form-control" required maxLength={512} {...field("title")} />
        </div>
        <div className="col-md-6">
          <label className="form-label" htmlFor={`${key}-ministry`}>{t("Responsible ministry")}</label>
          <select className="form-select" required {...field("ministry")}>
            <option value="">{t("Choose…")}</option>
            {ministryChoices("program", ministries).map((m) => (
              <option key={m.id} value={m.id}>{m.name}</option>
            ))}
          </select>
          <div className="form-text">{t("Its sector decides where the programme appears.")}</div>
        </div>
        <div className="col-12">
          <label className="form-label" htmlFor={`${key}-objective`}>{t("Objective")}</label>
          <select className="form-select" {...field("objective")}>
            <option value="">{t("None")}</option>
            {objectives.map((o) => (
              <option key={o.id} value={o.id}>{o.title}</option>
            ))}
          </select>
        </div>
        <div className="col-sm-4">
          <label className="form-label" htmlFor={`${key}-status`}>{t("Status")}</label>
          <select className="form-select" {...field("status")}>
            {PROGRAMME_STATUSES.map((s) => (
              <option key={s.value} value={s.value}>{t(s.label)}</option>
            ))}
          </select>
        </div>
        <div className="col-sm-4">
          <label className="form-label" htmlFor={`${key}-target_year`}>{t("Target year")}</label>
          <input className="form-control" type="number" min={2000} max={2100} {...field("target_year")} />
        </div>
        <div className="col-sm-4">
          <label className="form-label" htmlFor={`${key}-budget_ceiling`}>{t("Budget ceiling (USD)")}</label>
          <input className="form-control" type="number" min={0} step="0.01" {...field("budget_ceiling")} />
        </div>
        <div className="col-12">
          <label className="form-label" htmlFor={`${key}-description`}>{t("Description")}</label>
          <textarea className="form-control" rows={2} {...field("description")} />
        </div>
        <div className="col-12 d-flex flex-wrap gap-2">
          <button className="btn btn-primary btn-sm" disabled={busy || !ready}>{t("Save programme")}</button>
          <button type="button" className="btn btn-outline-secondary btn-sm" onClick={onCancel}>{t("Cancel")}</button>
          {programme && can("program", "delete") && !confirming && (
            <button
              type="button"
              className="btn btn-outline-danger btn-sm ms-auto"
              onClick={() => setConfirming(true)}
            >
              {t("Delete…")}
            </button>
          )}
          {confirming && (
            <div className="ms-auto d-flex flex-wrap align-items-center gap-2 small">
              {t("Its indicators and budget lines are kept.")}
              <button type="button" className="btn btn-danger btn-sm" disabled={busy} onClick={remove}>
                {t("Delete programme")}
              </button>
              <button
                type="button"
                className="btn btn-outline-secondary btn-sm"
                onClick={() => setConfirming(false)}
              >
                {t("Keep it")}
              </button>
            </div>
          )}
        </div>
      </div>
    </form>
  );
}
