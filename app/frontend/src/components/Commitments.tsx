"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { Confirm, Modal } from "@/components/Modal";
import { apiFetch, type Paginated } from "@/lib/api";
import { formatDate, useI18n } from "@/lib/i18n";
import { errorText, usd } from "@/lib/programmes";

export interface Commitment {
  id: number;
  stage: "commitment" | "obligation";
  date: string;
  amount: string;
  description: string;
  reference: string;
  paid: string;
  open: string;
}

const STAGES = { commitment: "Reserved", obligation: "Under contract" } as const;

export function useCommitments(allocation: number | null) {
  const [commitments, setCommitments] = useState<Commitment[]>([]);
  const [failed, setFailed] = useState(false);
  const reload = useCallback(async () => {
    if (allocation === null) return setCommitments([]);
    const d = await apiFetch<Paginated<Commitment>>(`/api/commitments/?allocation=${allocation}&page_size=500`);
    setCommitments(d.results);
    setFailed(false);
  }, [allocation]);
  useEffect(() => {
    setCommitments([]);
    setFailed(false);
    reload().catch(() => setFailed(true));
  }, [reload]);
  return { commitments, failed, reload };
}

const EMPTY = { id: 0, stage: "commitment", date: "", amount: "", description: "", reference: "" };

/** Money of a budget line set aside before it is paid. */
export function Commitments({
  allocation,
  commitments,
  failed,
  canCreate,
  canEdit,
  canDelete,
  onChanged,
}: {
  allocation: number;
  commitments: Commitment[];
  failed: boolean;
  canCreate: boolean;
  canEdit: boolean;
  canDelete: boolean;
  onChanged: () => Promise<unknown>;
}) {
  const { t } = useI18n();
  const [form, setForm] = useState<typeof EMPTY | null>(null);
  const [removing, setRemoving] = useState<Commitment | null>(null);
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
    const { id, ...body } = form;
    run(() =>
      apiFetch(`/api/commitments/${id ? `${id}/` : ""}`, {
        method: id ? "PATCH" : "POST",
        body: JSON.stringify({ allocation, ...body }),
      }),
    );
  }

  const open = (c?: Commitment) => {
    setError("");
    setForm(
      c
        ? { id: c.id, stage: c.stage, date: c.date, amount: String(Number(c.amount)), description: c.description, reference: c.reference }
        : { ...EMPTY, date: new Date().toISOString().slice(0, 10) },
    );
  };

  return (
    <>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
        <h2 className="h6 mb-0">{t("Commitments")}</h2>
        {canCreate && (
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => open()}>
            <i className="bi bi-plus-lg me-1" aria-hidden />
            {t("New commitment")}
          </button>
        )}
      </div>
      {failed ? (
        <LoadFailed className="mb-0" onRetry={() => onChanged().catch(() => {})} />
      ) : commitments.length === 0 ? (
        <p className="small text-secondary mb-0">
          {t("Nothing committed. Record a commitment when money is reserved or a contract is signed.")}
        </p>
      ) : (
        <table className="table table-sm align-middle mb-0">
          <thead>
            <tr>
              <th scope="col">{t("c.description")}</th>
              <th scope="col">{t("Stage")}</th>
              <th scope="col">{t("c.date")}</th>
              <th scope="col" className="text-end">{t("Amount")}</th>
              <th scope="col" className="text-end">{t("Paid")}</th>
              <th scope="col" className="text-end">{t("Still open")}</th>
              {(canEdit || canDelete) && <th scope="col" className="text-end">{t("c.actions")}</th>}
            </tr>
          </thead>
          <tbody>
            {commitments.map((c) => (
              <tr key={c.id}>
                <td>
                  {c.description}
                  {c.reference && <span className="d-block text-secondary small">{c.reference}</span>}
                </td>
                <td className="text-secondary">{t(STAGES[c.stage])}</td>
                <td className="text-secondary text-nowrap">{formatDate(c.date)}</td>
                <td className="text-end">{usd(c.amount)}</td>
                <td className="text-end">{usd(c.paid)}</td>
                <td className="text-end">{usd(c.open)}</td>
                {(canEdit || canDelete) && (
                  <td className="text-end text-nowrap">
                    {canEdit && (
                      <button type="button" className="btn btn-sm btn-link" onClick={() => open(c)}>
                        {t("c.edit")}<span className="visually-hidden"> {c.description}</span>
                      </button>
                    )}
                    {canDelete && (
                      <button
                        type="button"
                        className="btn btn-sm btn-link text-danger"
                        onClick={() => {
                          setError("");
                          setRemoving(c);
                        }}
                      >
                        {t("c.delete")}<span className="visually-hidden"> {c.description}</span>
                      </button>
                    )}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {form && (
        <Modal title={t(form.id ? "Edit commitment" : "New commitment")} onClose={() => setForm(null)}>
          <form onSubmit={save}>
            <div className="row g-3">
              <div className="col-12">
                <label className="form-label" htmlFor="com-description">{t("c.description")}</label>
                <input id="com-description" required maxLength={512} className="form-control" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              </div>
              <div className="col-sm-6">
                <label className="form-label" htmlFor="com-stage">{t("Stage")}</label>
                <select id="com-stage" className="form-select" value={form.stage} onChange={(e) => setForm({ ...form, stage: e.target.value })}>
                  <option value="commitment">{t("Reserved")}</option>
                  <option value="obligation">{t("Under contract")}</option>
                </select>
              </div>
              <div className="col-sm-6">
                <label className="form-label" htmlFor="com-reference">{t("Contract or order number")}</label>
                <input id="com-reference" maxLength={128} className="form-control" value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} />
              </div>
              <div className="col-sm-6">
                <label className="form-label" htmlFor="com-amount">{t("Amount (USD)")}</label>
                <input id="com-amount" type="number" step="0.01" min="0.01" required className="form-control" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
              </div>
              <div className="col-sm-6">
                <label className="form-label" htmlFor="com-date">{t("c.date")}</label>
                <input id="com-date" type="date" required className="form-control" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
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
          title={t("Delete this commitment?")}
          action={t("c.delete")}
          danger
          busy={busy}
          error={error}
          onConfirm={() => run(() => apiFetch(`/api/commitments/${removing.id}/`, { method: "DELETE" }))}
          onClose={() => setRemoving(null)}
        >
          <p className="mb-0">{t("The money becomes available again in the budget line.")}</p>
        </Confirm>
      )}
    </>
  );
}
