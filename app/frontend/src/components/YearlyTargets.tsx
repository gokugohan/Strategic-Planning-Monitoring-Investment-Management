"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { Confirm, Modal } from "@/components/Modal";
import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText, num } from "@/lib/programmes";

export interface YearlyTarget {
  id: number;
  year: number;
  value: string;
  source: string;
  actual: string | null;
  achievement: number | null;
}

/** The targets of an indicator for single years, before its final target. */
export function useYearlyTargets(indicator: string) {
  const [targets, setTargets] = useState<YearlyTarget[]>([]);
  const [failed, setFailed] = useState(false);
  const reload = useCallback(
    () =>
      apiFetch<Paginated<YearlyTarget>>(
        `/api/indicator-targets/?indicator=${indicator}&ordering=year&page_size=200`,
      ).then((d) => {
        setTargets(d.results);
        setFailed(false);
      }),
    [indicator],
  );
  useEffect(() => {
    reload().catch(() => setFailed(true));
  }, [reload]);
  return { targets, failed, reload };
}

const EMPTY = { id: 0, year: "", value: "", source: "" };

export function YearlyTargets({
  indicator,
  unit,
  targets,
  failed,
  canEdit,
  canDelete,
  onChanged,
}: {
  indicator: number;
  unit: string;
  targets: YearlyTarget[];
  failed: boolean;
  canEdit: boolean;
  canDelete: boolean;
  onChanged: () => Promise<unknown>;
}) {
  const { t } = useI18n();
  const [form, setForm] = useState<typeof EMPTY | null>(null);
  const [removing, setRemoving] = useState<YearlyTarget | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await action();
      setForm(null);
      setRemoving(null);
      await onChanged();
    } catch (e) {
      setError(errorText(e, t("c.saveFailed")));
    } finally {
      setBusy(false);
    }
  }

  function save(e: FormEvent) {
    e.preventDefault();
    if (!form) return;
    const body = { indicator, year: Number(form.year), value: form.value, source: form.source };
    run(() =>
      apiFetch(`/api/indicator-targets/${form.id ? `${form.id}/` : ""}`, {
        method: form.id ? "PATCH" : "POST",
        body: JSON.stringify(body),
      }),
    );
  }

  const open = (target?: YearlyTarget) => {
    setError("");
    setForm(
      target
        ? { id: target.id, year: String(target.year), value: String(Number(target.value)), source: target.source }
        : EMPTY,
    );
  };

  if (!targets.length && !canEdit && !failed) return null;
  return (
    <div className="card mb-3">
      <div className="card-header bg-transparent d-flex flex-wrap justify-content-between align-items-center gap-2">
        <h2 className="h6 mb-0">{t("Yearly targets")}</h2>
        {canEdit && (
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => open()}>
            <i className="bi bi-plus-lg me-1" aria-hidden />
            {t("New target")}
          </button>
        )}
      </div>
      {failed ? (
        <div className="card-body">
          <LoadFailed className="mb-0" onRetry={() => onChanged().catch(() => {})} />
        </div>
      ) : targets.length === 0 ? (
        <div className="card-body text-secondary small">
          {t("No yearly targets. Progress is measured against the final target.")}
        </div>
      ) : (
        <>
          <div className="table-responsive">
            <table className="table align-middle mb-0">
              <thead>
                <tr>
                  <th scope="col">{t("Year")}</th>
                  <th scope="col" className="text-end">{t("Target")} ({unit})</th>
                  <th scope="col" className="text-end">{t("Actual")}</th>
                  <th scope="col" className="text-end">{t("Achievement")}</th>
                  <th scope="col">{t("Set by")}</th>
                  {(canEdit || canDelete) && <th scope="col" className="text-end">{t("c.actions")}</th>}
                </tr>
              </thead>
              <tbody>
                {targets.map((r) => (
                  <tr key={r.id}>
                    <td className="fw-medium">{r.year}</td>
                    <td className="text-end">{num(r.value)}</td>
                    <td className="text-end">{num(r.actual)}</td>
                    <td className="text-end">{r.achievement === null ? "—" : `${r.achievement}%`}</td>
                    <td className="text-secondary">{r.source}</td>
                    {(canEdit || canDelete) && (
                      <td className="text-end text-nowrap">
                        {canEdit && (
                          <button type="button" className="btn btn-sm btn-link" onClick={() => open(r)}>
                            {t("c.edit")}<span className="visually-hidden"> {r.year}</span>
                          </button>
                        )}
                        {canDelete && (
                          <button
                            type="button"
                            className="btn btn-sm btn-link text-danger"
                            onClick={() => {
                              setError("");
                              setRemoving(r);
                            }}
                          >
                            {t("Delete")}<span className="visually-hidden"> {r.year}</span>
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="card-footer small text-secondary">
            {t("A value is measured against the target of its year, or the next one after it.")}
          </div>
        </>
      )}

      {form && (
        <Modal title={t(form.id ? "Edit target" : "New target")} onClose={() => setForm(null)}>
          <form onSubmit={save}>
            <div className="row g-3">
              <div className="col-6">
                <label className="form-label" htmlFor="target-year">{t("Year")}</label>
                <input id="target-year" type="number" min={1990} max={2100} required className="form-control" value={form.year} onChange={(e) => setForm({ ...form, year: e.target.value })} />
              </div>
              <div className="col-6">
                <label className="form-label" htmlFor="target-value">{t("Target")} ({unit})</label>
                <input id="target-value" type="number" step="any" required className="form-control" value={form.value} onChange={(e) => setForm({ ...form, value: e.target.value })} />
              </div>
              <div className="col-12">
                <label className="form-label" htmlFor="target-source">{t("Document or decision that set the target")}</label>
                <input id="target-source" required maxLength={255} className="form-control" value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} />
              </div>
            </div>
            {error && <div className="alert alert-danger py-2 mt-3 mb-0" role="alert">{error}</div>}
            <div className="d-flex justify-content-end gap-2 mt-3">
              <button type="button" className="btn btn-outline-secondary" onClick={() => setForm(null)}>{t("c.cancel")}</button>
              <button type="submit" className="btn btn-primary" disabled={busy}>{t(busy ? "c.saving" : "c.save")}</button>
            </div>
          </form>
        </Modal>
      )}
      {removing && (
        <Confirm
          title={t("Delete the target of {year}?", { year: removing.year })}
          action={t("Delete")}
          danger
          busy={busy}
          error={error}
          onConfirm={() => run(() => apiFetch(`/api/indicator-targets/${removing.id}/`, { method: "DELETE" }))}
          onClose={() => setRemoving(null)}
        >
          <p className="mb-0">{t("Values of that year are then measured against the next target.")}</p>
        </Confirm>
      )}
    </div>
  );
}
