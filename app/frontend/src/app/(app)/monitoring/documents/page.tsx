"use client";

import { useEffect, useRef, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { apiFetch, apiUpload, downloadFile, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";
import { SortTh, useSorted } from "@/components/SortTh";
import { useCan } from "@/lib/permissions";

interface Ministry {
  id: number;
  name: string;
}

interface DocumentRow {
  id: number;
  title: string;
  category: string;
  category_display: string;
  ministry_name: string;
  latest_version: number | null;
  latest_filename: string | null;
  version_count: number;
}

const CATEGORIES = [
  { value: "feasibility", label: "Feasibility study" },
  { value: "proposal", label: "Proposal" },
  { value: "contract", label: "Contract" },
  { value: "report", label: "Report" },
  { value: "evidence", label: "Evidence" },
  { value: "other", label: "Other" },
];

export default function DocumentsPage() {
  const { can, ministryChoices, ownMinistry } = useCan();
  const canCreate = can("document", "create");
  // Opening the form preselects the user's own ministry (the only choice for
  // ministry-scoped roles).
  const toggleForm = () => {
    setShowForm((s) => !s);
    if (ministry === "" && ownMinistry !== null) setMinistry(ownMinistry);
  };
  const { t } = useI18n();
  const [docs, setDocs] = useState<DocumentRow[]>([]);
  const [ministries, setMinistries] = useState<Ministry[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [failed, setFailed] = useState(false);

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("feasibility");
  const [ministry, setMinistry] = useState<number | "">("");
  const fileRef = useRef<HTMLInputElement>(null);
  const versionRefs = useRef<Record<number, HTMLInputElement | null>>({});

  async function load() {
    const data = await apiFetch<Paginated<DocumentRow>>("/api/documents/?page_size=1000");
    setDocs(data.results);
  }

  useEffect(() => {
    Promise.all([
      load(),
      apiFetch<Paginated<Ministry>>("/api/ministries/?page_size=100").then((d) =>
        setMinistries(d.results),
      ),
    ])
      .catch(() => setFailed(true))
      .finally(() => setLoading(false));
  }, []);

  const { sorted, sort, setSort } = useSorted(docs, {
    title: (d) => d.title,
    category: (d) => t(d.category_display),
    ministry: (d) => d.ministry_name,
    versions: (d) => d.version_count,
  });

  async function onUpload(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    const file = fileRef.current?.files?.[0];
    if (ministry === "" || !file) {
      setError(t("Ministry and file are required."));
      return;
    }
    setSaving(true);
    try {
      const fd = new FormData();
      fd.append("title", title);
      fd.append("category", category);
      fd.append("ministry", String(ministry));
      fd.append("file", file);
      await apiUpload("/api/documents/", fd);
      setTitle("");
      setMinistry("");
      if (fileRef.current) fileRef.current.value = "";
      setShowForm(false);
      await load();
    } catch (err) {
      setError(errorText(err, t("Upload failed.")));
    } finally {
      setSaving(false);
    }
  }

  async function onAddVersion(docId: number) {
    const input = versionRefs.current[docId];
    const file = input?.files?.[0];
    if (!file) return;
    setError("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      await apiUpload(`/api/documents/${docId}/versions/`, fd);
      if (input) input.value = "";
      await load();
    } catch (err) {
      setError(errorText(err, t("Failed to add version.")));
    }
  }

  async function onDownload(doc: DocumentRow) {
    try {
      await downloadFile(`/api/documents/${doc.id}/download/`, doc.latest_filename || "document");
    } catch {
      setError(t("Download failed."));
    }
  }

  return (
    <div>
      <div className="d-flex flex-wrap gap-2 align-items-center justify-content-between mb-4">
        <h1 className="h3 fw-semibold mb-0">{t("documents.title")}</h1>
        {canCreate && (
          <button onClick={toggleForm} className="btn btn-primary">
            {showForm ? t("common.cancel") : t("documents.upload")}
          </button>
        )}
      </div>

      {error && <div className="alert alert-danger py-2 small">{error}</div>}

      {showForm && (
        <form onSubmit={onUpload} className="card mb-4">
          <div className="card-body">
            <div className="row g-3">
              <div className="col-12 col-md-5">
                <label htmlFor="src-title" className="form-label">{t("documents.field.title")}</label>
                <input id="src-title"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-6 col-md-3">
                <label htmlFor="src-category" className="form-label">{t("documents.field.category")}</label>
                <select id="src-category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="form-select"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c.value} value={c.value}>
                      {t(c.label)}
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-6 col-md-4">
                <label htmlFor="src-ministry" className="form-label">{t("documents.field.ministry")}</label>
                <select id="src-ministry"
                  value={ministry}
                  onChange={(e) => setMinistry(e.target.value ? Number(e.target.value) : "")}
                  className="form-select"
                  required
                >
                  <option value="">—</option>
                  {ministryChoices("document", ministries).map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-12">
                <label htmlFor="src-file" className="form-label">{t("documents.field.file")}</label>
                <input id="src-file" ref={fileRef} type="file" required className="form-control" />
              </div>
              <div className="col-12">
                <button type="submit" disabled={saving} className="btn btn-primary">
                  {saving ? t("common.loading") : t("documents.upload")}
                </button>
              </div>
            </div>
          </div>
        </form>
      )}

      <div className="card">
        {loading ? (
          <div className="card-body text-secondary small">{t("common.loading")}</div>
        ) : failed ? (
          <div className="card-body"><LoadFailed className="mb-0" /></div>
        ) : docs.length === 0 ? (
          <div className="card-body text-secondary small">{t("documents.empty")}</div>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle mb-0">
              <thead className="table-light">
                <tr>
                  <SortTh by="title" sort={sort} onSort={setSort}>{t("documents.field.title")}</SortTh>
                  <SortTh by="category" sort={sort} onSort={setSort}>{t("documents.field.category")}</SortTh>
                  <SortTh by="ministry" sort={sort} onSort={setSort}>{t("documents.field.ministry")}</SortTh>
                  <SortTh by="versions" sort={sort} onSort={setSort}>{t("documents.field.versions")}</SortTh>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((doc) => (
                  <tr key={doc.id}>
                    <td>
                      <span className="fw-medium">{doc.title}</span>
                      {doc.latest_filename && (
                        <span className="d-block text-secondary small">
                          {doc.latest_filename}
                        </span>
                      )}
                    </td>
                    <td className="text-secondary">{t(doc.category_display)}</td>
                    <td className="text-secondary">{doc.ministry_name}</td>
                    <td className="text-secondary">
                      v{doc.latest_version ?? 0} ({doc.version_count})
                    </td>
                    <td>
                      <div className="d-flex flex-wrap gap-2 align-items-center">
                        <button
                          className="btn btn-sm btn-outline-primary"
                          onClick={() => onDownload(doc)}
                        >
                          {t("documents.download")}
                        </button>
                        <label className="btn btn-sm btn-outline-secondary mb-0">
                          {t("documents.newVersion")}
                          <input
                            ref={(el) => {
                              versionRefs.current[doc.id] = el;
                            }}
                            type="file"
                            hidden
                            onChange={() => onAddVersion(doc.id)}
                          />
                        </label>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
