"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ApiError, apiFetch } from "@/lib/api";
import { formatDate, useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";

interface Criterion {
  id: number;
  name: string;
  description: string;
  weight: number;
}
interface Score {
  criterion: number;
  name: string;
  weight: number;
  score: number;
  comment: string;
}
interface Appraisal {
  id: number;
  reviewer: string;
  mine: boolean;
  conflict: string;
  scores: Score[];
  total: number | null;
  recommendation: "" | "approve" | "revise" | "reject";
  comment: string;
  scored_at: string;
  outdated: boolean;
}
interface Overview {
  max_score: number;
  criteria: Criterion[];
  may_score: boolean;
  average: number | null;
  counted: number;
  appraisals: Appraisal[];
}

const ADVICE = { approve: "Approve", revise: "Request a revision", reject: "Reject" } as const;

/** The reviewers' scores of a proposal, and the form of the signed-in reviewer.
 * Shows nothing to people who may not read them (the server decides). */
export function AppraisalPanel({ proposal }: { proposal: number }) {
  const { t } = useI18n();
  const [data, setData] = useState<Overview | null>(null);
  const [failed, setFailed] = useState(false);
  const [editing, setEditing] = useState(false);
  const [scores, setScores] = useState<Record<number, { score: string; comment: string }>>({});
  const [advice, setAdvice] = useState<Appraisal["recommendation"]>("");
  const [comment, setComment] = useState("");
  const [hasConflict, setHasConflict] = useState(false);
  const [conflict, setConflict] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const url = `/api/project-proposals/${proposal}/appraisal/`;

  const load = useCallback(async () => {
    setData(null);
    setFailed(false);
    setEditing(false);
    try {
      setData(await apiFetch<Overview>(url));
    } catch (e) {
      setFailed(!(e instanceof ApiError && e.status === 403));
    }
  }, [url]);
  useEffect(() => {
    load();
  }, [load]);

  if (failed) return <div className="alert alert-danger py-2 small" role="alert">{t("c.loadFailed")}</div>;
  if (!data) return null;
  const mine = data.appraisals.find((a) => a.mine);

  function open() {
    setScores(
      Object.fromEntries(
        data!.criteria.map((c) => {
          const old = mine?.scores.find((s) => s.criterion === c.id);
          return [c.id, { score: old ? String(old.score) : "", comment: old?.comment ?? "" }];
        }),
      ),
    );
    setAdvice(mine?.recommendation ?? "");
    setComment(mine?.comment ?? "");
    setConflict(mine?.conflict ?? "");
    setHasConflict(Boolean(mine?.conflict));
    setError("");
    setEditing(true);
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const body = hasConflict
      ? { conflict }
      : {
          scores: data!.criteria.map((c) => ({ criterion: c.id, score: Number(scores[c.id].score), comment: scores[c.id].comment })),
          recommendation: advice,
          comment,
        };
    try {
      setData(await apiFetch<Overview>(url, { method: "PUT", body: JSON.stringify(body) }));
      setEditing(false);
    } catch (err) {
      setError(errorText(err, t("c.saveFailed")));
    } finally {
      setBusy(false);
    }
  }

  const weights = data.criteria.reduce((sum, c) => sum + c.weight, 0);
  return (
    <section className="mb-4" aria-labelledby="appraisal-title">
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
        <h3 id="appraisal-title" className="h6 fw-semibold text-uppercase text-secondary mb-0">
          <i className="bi bi-clipboard-check me-1" aria-hidden /> {t("Appraisal")}
        </h3>
        {data.may_score && data.criteria.length > 0 && !editing && (
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={open}>
            {t(mine ? "Change my scores" : "Score this proposal")}
          </button>
        )}
      </div>

      {data.average !== null ? (
        <p className="mb-2">
          <span className="fs-4 fw-semibold">{data.average}</span>
          <span className="text-secondary"> / 100 · {t("Average of {n} appraisals", { n: data.counted })}</span>
        </p>
      ) : (
        <p className="small text-secondary mb-2">
          {t(data.criteria.length ? "Not scored yet." : "No appraisal criteria have been defined yet.")}
        </p>
      )}

      {editing && (
        <form className="border rounded p-3 mb-3" onSubmit={save}>
          <div className="form-check mb-3">
            <input id="conflict" type="checkbox" className="form-check-input" checked={hasConflict} onChange={(e) => setHasConflict(e.target.checked)} />
            <label className="form-check-label" htmlFor="conflict">{t("I have a conflict of interest")}</label>
          </div>
          {hasConflict ? (
            <div>
              <label className="form-label" htmlFor="conflict-text">{t("Which one? You then give no scores.")}</label>
              <textarea id="conflict-text" className="form-control" rows={2} required maxLength={1000} value={conflict} onChange={(e) => setConflict(e.target.value)} />
            </div>
          ) : (
            <>
              <p className="small text-secondary">{t("From 0 (not met) to {max} (fully met).", { max: data.max_score })}</p>
              {data.criteria.map((c) => (
                <div key={c.id} className="row g-2 mb-3">
                  <div className="col-12">
                    <span className="fw-medium">{t(c.name)}</span>
                    <span className="small text-secondary"> · {Math.round((c.weight / weights) * 100)}%</span>
                    {c.description && <div className="small text-secondary">{c.description}</div>}
                  </div>
                  <div className="col-4 col-sm-3">
                    <select
                      className="form-select form-select-sm"
                      aria-label={`${t("Score")}: ${t(c.name)}`}
                      required
                      value={scores[c.id].score}
                      onChange={(e) => setScores({ ...scores, [c.id]: { ...scores[c.id], score: e.target.value } })}
                    >
                      <option value="">—</option>
                      {Array.from({ length: data.max_score + 1 }, (_, i) => <option key={i} value={i}>{i}</option>)}
                    </select>
                  </div>
                  <div className="col-8 col-sm-9">
                    <input
                      className="form-control form-control-sm"
                      aria-label={`${t("Comment")}: ${t(c.name)}`}
                      placeholder={t("Comment")}
                      maxLength={1000}
                      value={scores[c.id].comment}
                      onChange={(e) => setScores({ ...scores, [c.id]: { ...scores[c.id], comment: e.target.value } })}
                    />
                  </div>
                </div>
              ))}
              <div className="mb-3">
                <label className="form-label" htmlFor="advice">{t("Recommendation")}</label>
                <select id="advice" className="form-select" required value={advice} onChange={(e) => setAdvice(e.target.value as Appraisal["recommendation"])}>
                  <option value="">{t("c.select")}</option>
                  {Object.entries(ADVICE).map(([value, label]) => <option key={value} value={value}>{t(label)}</option>)}
                </select>
              </div>
              <label className="form-label" htmlFor="appraisal-comment">{t("Explanation")}</label>
              <textarea id="appraisal-comment" className="form-control" rows={2} required maxLength={2000} value={comment} onChange={(e) => setComment(e.target.value)} />
            </>
          )}
          {error && <div className="alert alert-danger py-2 mt-3 mb-0" role="alert">{error}</div>}
          <div className="d-flex justify-content-end gap-2 mt-3">
            <button type="button" className="btn btn-outline-secondary" onClick={() => setEditing(false)}>{t("c.cancel")}</button>
            <button type="submit" className="btn btn-primary" disabled={busy}>{t(busy ? "c.saving" : "c.save")}</button>
          </div>
        </form>
      )}

      {data.appraisals.map((a) => (
        <details key={a.id} className="border rounded p-2 mb-2 small">
          <summary>
            <span className="fw-medium">{a.reviewer}</span>
            {" · "}
            {a.conflict ? t("Conflict of interest declared") : `${a.total} / 100 · ${a.recommendation && t(ADVICE[a.recommendation])}`}
            {a.outdated && <span className="badge badge-soft-secondary ms-2">{t("Earlier version, not counted")}</span>}
          </summary>
          <div className="mt-2">
            {a.conflict ? (
              <p className="mb-0">{a.conflict}</p>
            ) : (
              <>
                <div className="table-responsive">
                  <table className="table table-sm mb-2">
                    <thead>
                      <tr>
                        <th scope="col">{t("Criterion")}</th>
                        <th scope="col" className="text-end">{t("Weight")}</th>
                        <th scope="col" className="text-end">{t("Score")}</th>
                        <th scope="col">{t("Comment")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {a.scores.map((s) => (
                        <tr key={s.criterion}>
                          <td>{t(s.name)}</td>
                          <td className="text-end">{s.weight}</td>
                          <td className="text-end">{s.score}</td>
                          <td>{s.comment || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mb-1">{a.comment}</p>
              </>
            )}
            <div className="text-secondary">{formatDate(a.scored_at)}</div>
          </div>
        </details>
      ))}
      <p className="small text-secondary mb-0">{t("Scores are advice. They do not decide, and the author does not see them.")}</p>
    </section>
  );
}
