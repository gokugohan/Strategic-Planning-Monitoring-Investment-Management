"use client";

/* Approved investment projects that have been published, for anyone. */

import { useEffect, useState } from "react";

import { API_BASE, apiFetch } from "@/lib/api";
import { formatDate } from "@/lib/i18n";
import { usePublicText } from "@/lib/publicText";

interface Row {
  code: string;
  title: string;
  summary: string;
  ministry: string;
  municipality: string | null;
  published_on: string;
}

export default function PublicProjectsPage() {
  const t = usePublicText();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [search, setSearch] = useState("");

  useEffect(() => {
    apiFetch<{ rows: Row[] }>("/api/open-data/projects/")
      .then((d) => setRows(d.rows))
      .catch(() => setFailed(true));
  }, []);

  if (failed) return <div className="alert alert-warning">{t("loadError")}</div>;
  if (!rows) return <div className="text-secondary">…</div>;

  const q = search.trim().toLowerCase();
  const shown = rows.filter((r) =>
    [r.code, r.title, r.ministry, r.municipality ?? ""].some((v) => v.toLowerCase().includes(q)),
  );
  return (
    <div>
      <h1 className="h3 fw-semibold mb-1">{t("projects")}</h1>
      <p className="text-secondary mb-4">{t("projectsText")}</p>
      {rows.length === 0 ? (
        <div className="card">
          <div className="card-body text-secondary">{t("noProjects")}</div>
        </div>
      ) : (
        <>
          <div className="d-flex flex-wrap gap-2 align-items-end justify-content-between mb-3">
            <div>
              <label className="form-label small text-secondary mb-1" htmlFor="p-search">{t("searchProjects")}</label>
              <input id="p-search" type="search" className="form-control form-control-sm" value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <a className="btn btn-sm btn-outline-secondary" href={`${API_BASE}/api/open-data/projects/?fmt=csv`}>
              {t("downloadCsv")}
            </a>
          </div>
          {shown.length === 0 && <p className="text-secondary">{t("noProjectsMatch")}</p>}
          <div className="row g-3">
            {shown.map((r) => (
              <div key={r.code} className="col-md-6">
                <div className="card h-100">
                  <div className="card-body">
                    <h2 className="h6 mb-1">{r.title}</h2>
                    <p className="small text-secondary mb-2">
                      {[r.code, r.ministry, r.municipality].filter(Boolean).join(" · ")}
                    </p>
                    <p className="mb-2" style={{ whiteSpace: "pre-line" }}>{r.summary}</p>
                    <p className="small text-secondary mb-0">{t("publishedOn")} {formatDate(r.published_on)}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
