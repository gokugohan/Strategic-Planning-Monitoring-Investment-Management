"use client";

import { useEffect, useState } from "react";

import { Confirm } from "@/components/Modal";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";

interface Waiting {
  project: number;
  code: string;
  title: string;
  summary: string;
  prepared_by: string | null;
  prepared_at: string;
}

const URL = "/api/projects/publications/";

/** Publishes every project text that waits for this person, after showing them. */
export function PublishWaiting({ onPublished }: { onPublished: () => void }) {
  const { t } = useI18n();
  const [rows, setRows] = useState<Waiting[]>([]);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = () => apiFetch<{ rows: Waiting[] }>(URL).then((d) => setRows(d.rows)).catch(() => setRows([]));
  useEffect(() => {
    load();
  }, []);

  async function publish() {
    setBusy(true);
    setError("");
    try {
      const texts = rows.map(({ project, prepared_at }) => ({ project, prepared_at }));
      const done = await apiFetch<{ published: number; skipped: number }>(URL, {
        method: "POST",
        body: JSON.stringify({ texts }),
      });
      setNotice(
        [
          t("Projects published: {n}.", { n: done.published }),
          done.skipped > 0 ? t("Not published, because they changed in the meantime: {n}.", { n: done.skipped }) : "",
        ].join(" ").trim(),
      );
      setAsking(false);
      await load();
      onPublished();
    } catch (e) {
      setError(errorText(e, t("c.saveFailed")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {rows.length > 0 && (
        <button type="button" className="btn btn-sm btn-primary" onClick={() => { setError(""); setNotice(""); setAsking(true); }}>
          {t("Publish all waiting ({n})", { n: rows.length })}
        </button>
      )}
      {notice && <div className="alert alert-success py-2 small w-100 mb-0" role="status">{notice}</div>}
      {asking && (
        <Confirm
          title={t("Publish these projects?")}
          action={t("Publish all")}
          busy={busy}
          error={error}
          onConfirm={publish}
          onClose={() => setAsking(false)}
        >
          <p>{t("Read the texts first. Anyone will be able to read them, without signing in.")}</p>
          <div className="border rounded overflow-auto" style={{ maxHeight: "45vh" }} tabIndex={0} role="region" aria-label={t("Project texts waiting to be published")}>
            <ul className="list-group list-group-flush">
              {rows.map((r) => (
                <li key={r.project} className="list-group-item">
                  <span className="fw-medium d-block">{r.title}</span>
                  <span className="small text-secondary d-block">{r.code} · {r.prepared_by ?? "—"}</span>
                  <span className="small d-block text-break" style={{ whiteSpace: "pre-line" }}>{r.summary}</span>
                </li>
              ))}
            </ul>
          </div>
        </Confirm>
      )}
    </>
  );
}
