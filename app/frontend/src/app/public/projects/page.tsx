"use client";

/* Approved investment projects that have been published, for anyone. */

import { useEffect, useState } from "react";

import styles from "@/components/public/public.module.css";
import { API_BASE, apiFetch } from "@/lib/api";
import { formatDate, useI18n } from "@/lib/i18n";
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
  const { t: phrase } = useI18n();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [search, setSearch] = useState("");
  const [ministry, setMinistry] = useState("");

  useEffect(() => {
    apiFetch<{ rows: Row[] }>("/api/open-data/projects/")
      .then((d) => setRows(d.rows))
      .catch(() => setFailed(true));
  }, []);

  const q = search.trim().toLowerCase();
  const shown = (rows ?? []).filter(
    (r) =>
      (!ministry || r.ministry === ministry) &&
      [r.code, r.title, r.ministry, r.municipality ?? ""].some((v) => v.toLowerCase().includes(q)),
  );
  const ministries = [...new Set((rows ?? []).map((r) => r.ministry))].sort();
  return (
    <div className="container-xl py-4">
      <h1 className="h3 fw-bold mb-1">{t("projects")}</h1>
      <p className="mb-4">{t("projectsText")}</p>
      {!rows ? (
        <div className={styles.panel} role={failed ? "alert" : "status"}>{failed ? t("loadError") : phrase("common.loading")}</div>
      ) : rows.length === 0 ? (
        <div className={styles.panel}>{t("noProjects")}</div>
      ) : (
        <>
          <div className="row g-2 align-items-end mb-3">
            <div className="col-12 col-md-5">
              <label className="form-label small mb-1" htmlFor="p-search">{t("searchProjects")}</label>
              <input id="p-search" type="search" className="form-control" value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <div className="col-12 col-md-4">
              <label className="form-label small mb-1" htmlFor="p-ministry">{t("ministry")}</label>
              <select id="p-ministry" className="form-select" value={ministry} onChange={(e) => setMinistry(e.target.value)}>
                <option value="">{t("allMinistries")}</option>
                {ministries.map((m) => <option key={m}>{m}</option>)}
              </select>
            </div>
            <div className="col-12 col-md-3 text-md-end">
              <a className="btn btn-outline-secondary" href={`${API_BASE}/api/open-data/projects/?fmt=csv`}>
                <i className="bi bi-download me-1" aria-hidden="true" />
                {t("downloadCsv")}
              </a>
            </div>
          </div>
          <div aria-live="polite">{shown.length === 0 && <p>{t("noProjectsMatch")}</p>}</div>
          <ul className={styles.rows}>
            {shown.map((r) => (
              <li key={r.code} className={styles.project}>
                <div>
                  <h2 className="h6 mb-1">{r.title}</h2>
                  <p className="mb-0 text-break" style={{ whiteSpace: "pre-line" }}>{r.summary}</p>
                </div>
                <dl className="small mb-0">
                  {[[t("ministry"), r.ministry], [t("municipality"), r.municipality], [t("publishedOn"), formatDate(r.published_on)], [t("code"), r.code]]
                    .filter(([, value]) => value)
                    .map(([label, value]) => (
                      <div key={label}>
                        <dt className="d-inline fw-normal text-secondary">{label}: </dt>
                        <dd className="d-inline">{value}</dd>
                      </div>
                    ))}
                </dl>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
