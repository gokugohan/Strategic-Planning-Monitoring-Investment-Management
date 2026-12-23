"use client";

import { useEffect, useState, type FormEvent } from "react";

import { Confirm } from "@/components/Modal";
import { apiFetch } from "@/lib/api";
import { formatDate, useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";

interface Publication {
  summary: string;
  prepared_by: string | null;
  prepared_at: string | null;
  published_by: string | null;
  published_at: string | null;
  can_write: boolean;
  can_publish: boolean;
  can_withdraw: boolean;
  needs_other_publisher: boolean;
}

/** What the public may read about the project, and the step that publishes it. */
export function PublicationCard({ projectId }: { projectId: number }) {
  const { t } = useI18n();
  const url = `/api/projects/${projectId}/publication/`;
  const [data, setData] = useState<Publication | null>(null);
  const [text, setText] = useState<string | null>(null);
  const [asking, setAsking] = useState<"publish" | "withdraw" | null>(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<Publication>(url).then(setData).catch(() => setData(null));
  }, [url]);

  async function run(method: "PUT" | "POST", body: object) {
    setBusy(true);
    setError("");
    try {
      setData(await apiFetch<Publication>(url, { method, body: JSON.stringify(body) }));
      setText(null);
      setAsking(null);
      setReason("");
    } catch (e) {
      setError(errorText(e, t("c.saveFailed")));
    } finally {
      setBusy(false);
    }
  }

  if (!data) return null;
  const published = Boolean(data.published_at);
  const ask = (action: "publish" | "withdraw") => {
    setError("");
    setAsking(action);
  };

  return (
    <div className="card mb-3">
      <div className="card-body">
        <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
          <h2 className="h6 mb-0">{t("Public page")}</h2>
          <span className={`badge ${published ? "badge-soft-success" : "badge-soft-secondary"}`}>
            {t(published ? "Published" : data.summary ? "Waiting to be published" : "Not public")}
          </span>
        </div>
        <p className="small text-secondary">
          {t("Once published, anyone can read the code, title, this text, the ministry and the municipality. Costs, documents, comments and names stay internal.")}
        </p>

        {text !== null ? (
          <form onSubmit={(e: FormEvent) => { e.preventDefault(); run("PUT", { summary: text }); }}>
            <label className="form-label" htmlFor="public-text">{t("Text for the public")}</label>
            <textarea id="public-text" className="form-control" rows={4} maxLength={2000} required value={text} onChange={(e) => setText(e.target.value)} />
            {published && (
              <div className="form-text">{t("After a change the project leaves the public pages until it is published again.")}</div>
            )}
            {error && <div className="alert alert-danger py-2 mt-3 mb-0" role="alert">{error}</div>}
            <div className="d-flex gap-2 mt-3">
              <button type="submit" className="btn btn-sm btn-primary" disabled={busy}>{t(busy ? "c.saving" : "c.save")}</button>
              <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setText(null)}>{t("c.cancel")}</button>
            </div>
          </form>
        ) : (
          <>
            {data.summary && <p style={{ whiteSpace: "pre-line" }}>{data.summary}</p>}
            {data.prepared_at && (
              <p className="small text-secondary">
                {t("Written by {name} on {date}.", { name: data.prepared_by ?? "—", date: formatDate(data.prepared_at) })}{" "}
                {data.published_at &&
                  t("Published by {name} on {date}.", { name: data.published_by ?? "—", date: formatDate(data.published_at) })}
              </p>
            )}
            {data.needs_other_publisher && !published && (
              <p className="small text-secondary">
                {t("You wrote this text or the proposal, so another person must publish it.")}
              </p>
            )}
            <div className="d-flex flex-wrap gap-2">
              {data.can_publish && !published && (
                <button type="button" className="btn btn-sm btn-primary" onClick={() => ask("publish")}>{t("Publish")}</button>
              )}
              {data.can_write && (
                <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => { setError(""); setText(data.summary); }}>
                  {t(data.summary ? "Change the text" : "Write the text")}
                </button>
              )}
              {data.can_withdraw && published && (
                <button type="button" className="btn btn-sm btn-outline-danger" onClick={() => ask("withdraw")}>{t("Withdraw")}</button>
              )}
            </div>
          </>
        )}
      </div>

      {asking && (
        <Confirm
          title={t(asking === "publish" ? "Publish this project?" : "Withdraw this project from the public pages?")}
          action={t(asking === "publish" ? "Publish" : "Withdraw")}
          danger={asking === "withdraw"}
          busy={busy}
          error={error}
          onConfirm={() => run("POST", { action: asking, reason })}
          onClose={() => setAsking(null)}
        >
          {asking === "publish" ? (
            <p className="mb-0">{t("Anyone will be able to read it, without signing in.")}</p>
          ) : (
            <>
              <label className="form-label" htmlFor="withdraw-reason">{t("c.reason")}</label>
              <input id="withdraw-reason" className="form-control" required value={reason} onChange={(e) => setReason(e.target.value)} />
            </>
          )}
        </Confirm>
      )}
    </div>
  );
}
