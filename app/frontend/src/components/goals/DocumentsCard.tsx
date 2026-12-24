"use client";

import { useState } from "react";

import { apiUpload } from "@/lib/api";
import { day } from "@/lib/goals";
import { errorText } from "@/lib/programmes";
import { useI18n } from "@/lib/i18n";

export interface Doc {
  id: number;
  title: string;
  category_display: string;
  download_url: string;
  created_at: string;
}

/** Supporting documentation of a goal or proposal (plans, reports, evidence). */
export function DocumentsCard({ entityType, entityId, ministry, docs, canUpload, onChanged }: {
  entityType: "planning.strategicgoal" | "proposals.projectproposal";
  entityId: number;
  ministry: number;
  docs: Doc[];
  canUpload: boolean;
  onChanged: (message: string) => Promise<void>;
}) {
  const { t } = useI18n();
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("report");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function upload(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    const fd = new FormData();
    fd.append("title", title || file.name);
    fd.append("category", category);
    fd.append("ministry", String(ministry));
    fd.append("entity_type", entityType);
    fd.append("entity_id", String(entityId));
    fd.append("file", file);
    try {
      await apiUpload("/api/documents/", fd);
      setFile(null);
      setTitle("");
      (e.target as HTMLFormElement).reset();
      await onChanged(t("Document attached."));
    } catch (err) {
      setError(errorText(err, t("Could not upload the file.")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card mb-3">
      <div className="card-header bg-transparent">
        <h2 className="h6 mb-0">{t("Supporting documents")}</h2>
      </div>
      {canUpload && (
        <form className="card-body border-bottom small" onSubmit={upload} data-export-ignore>
          <label className="form-label small mb-1" htmlFor="gd-file">{t("File")}</label>
          <input id="gd-file" type="file" required className="form-control form-control-sm mb-2" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          <div className="row g-2">
            <div className="col-7">
              <label className="visually-hidden" htmlFor="gd-title">{t("Title")}</label>
              <input id="gd-title" className="form-control form-control-sm" placeholder={t("Title (file name if blank)")} value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <div className="col-5">
              <label className="visually-hidden" htmlFor="gd-cat">{t("Type")}</label>
              <select id="gd-cat" className="form-select form-select-sm" value={category} onChange={(e) => setCategory(e.target.value)}>
                <option value="report">{t("Report")}</option>
                <option value="evidence">{t("Evidence")}</option>
                <option value="other">{t("Other")}</option>
              </select>
            </div>
          </div>
          {error && <div className="text-danger mt-2" role="alert">{error}</div>}
          <button className="btn btn-sm btn-primary mt-2" disabled={busy || !file}>{t("Upload")}</button>
        </form>
      )}
      {docs.length === 0 ? (
        <div className="card-body text-secondary small">{t("No documents attached.")}</div>
      ) : (
        <ul className="list-group list-group-flush">
          {docs.map((d) => (
            <li key={d.id} className="list-group-item bg-transparent small d-flex justify-content-between align-items-center gap-2">
              <span>
                <i className="bi bi-paperclip me-1" aria-hidden="true" />
                {d.title}
                <span className="text-secondary"> · {t(d.category_display)} · {day(d.created_at)}</span>
              </span>
              <a href={d.download_url} className="btn btn-sm btn-link" data-export-ignore>{t("Download")}</a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
