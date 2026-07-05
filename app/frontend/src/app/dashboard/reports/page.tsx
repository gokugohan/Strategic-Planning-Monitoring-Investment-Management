"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { apiFetch, downloadFile } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

interface ReportDef {
  key: string;
  name: string;
  description: string;
  columns: string[];
  formats: string[];
}

const EXT: Record<string, string> = { csv: "csv", json: "json", xlsx: "xlsx", pdf: "pdf" };

const FMT_ICONS: Record<string, string> = {
  csv: "bi-filetype-csv",
  json: "bi-filetype-json",
  xlsx: "bi-file-earmark-spreadsheet",
  pdf: "bi-file-earmark-pdf",
};

const FMT_COLORS: Record<string, string> = {
  csv: "btn-outline-success",
  json: "btn-outline-secondary",
  xlsx: "btn-outline-primary",
  pdf: "btn-outline-danger",
};

export default function ReportsPage() {
  const { t } = useI18n();
  const [reports, setReports] = useState<ReportDef[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [activeTab, setActiveTab] = useState("canned");

  useEffect(() => {
    apiFetch<ReportDef[]>("/api/reports/")
      .then(setReports)
      .catch(() => setError("Failed to load reports."))
      .finally(() => setLoading(false));
  }, []);

  async function onDownload(key: string, fmt: string) {
    setBusy(`${key}:${fmt}`);
    setError("");
    try {
      await downloadFile(`/api/reports/${key}/export/?fmt=${fmt}`, `${key}.${EXT[fmt]}`);
    } catch {
      setError("Download failed.");
    } finally {
      setBusy("");
    }
  }

  return (
    <div>
      <div className="d-flex align-items-center justify-content-between mb-4">
        <h1 className="h3 fw-semibold mb-0">{t("reports.title")}</h1>
        <Link href="/dashboard/reports/builder" className="btn btn-primary">
          <i className="bi bi-magic me-1" /> Custom Report Builder
        </Link>
      </div>

      {error && <div className="alert alert-danger py-2 small">{error}</div>}

      {/* Tabs */}
      <ul className="nav nav-pills mb-4 gap-2">
        <li className="nav-item">
          <button
            className={`nav-link rounded-pill ${activeTab === "canned" ? "active bg-primary text-white" : "bg-white text-dark border"}`}
            onClick={() => setActiveTab("canned")}
          >
            <i className="bi bi-archive me-1" /> Pre-Built Reports
          </button>
        </li>
        <li className="nav-item">
          <button
            className={`nav-link rounded-pill ${activeTab === "builder" ? "active bg-primary text-white" : "bg-white text-dark border"}`}
            onClick={() => setActiveTab("builder")}
          >
            <i className="bi bi-magic me-1" /> Custom Builder
          </button>
        </li>
      </ul>

      {activeTab === "canned" && (
        <>
          {loading ? (
            <p className="text-secondary small">{t("common.loading")}</p>
          ) : reports.length === 0 ? (
            <p className="text-secondary small">{t("reports.empty")}</p>
          ) : (
            <div className="row g-3">
              {reports.map((r) => (
                <div key={r.key} className="col-12 col-lg-6">
                  <div className="card h-100">
                    <div className="card-body">
                      <div className="d-flex align-items-start gap-3 mb-3">
                        <div
                          className="rounded-circle d-flex align-items-center justify-content-center flex-shrink-0"
                          style={{ width: 44, height: 44, background: "rgba(206,17,38,0.08)" }}
                        >
                          <i className="bi bi-file-earmark-bar-graph text-primary fs-5" />
                        </div>
                        <div>
                          <h2 className="h6 fw-bold mb-1">{r.name}</h2>
                          <p className="text-secondary small mb-0">{r.description}</p>
                        </div>
                      </div>

                      <div className="mb-3">
                        <div className="d-flex flex-wrap gap-1">
                          {r.columns.map((col) => (
                            <span key={col} className="badge bg-light text-dark border" style={{ fontSize: "0.7rem" }}>
                              {col}
                            </span>
                          ))}
                        </div>
                      </div>

                      <div className="d-flex flex-wrap gap-2">
                        {r.formats.map((fmt) => (
                          <button
                            key={fmt}
                            disabled={busy === `${r.key}:${fmt}`}
                            onClick={() => onDownload(r.key, fmt)}
                            className={`btn btn-sm ${FMT_COLORS[fmt] || "btn-outline-secondary"}`}
                          >
                            {busy === `${r.key}:${fmt}` ? (
                              <span className="spinner-border spinner-border-sm me-1" />
                            ) : (
                              <i className={`bi ${FMT_ICONS[fmt] || "bi-download"} me-1`} />
                            )}
                            {fmt.toUpperCase()}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {activeTab === "builder" && (
        <div className="card">
          <div className="card-body text-center py-5">
            <i className="bi bi-magic text-primary opacity-75 mb-3" style={{ fontSize: "3rem" }} />
            <h3 className="h5 fw-bold">Custom Report Builder</h3>
            <p className="text-muted mb-4">
              Compose quarterly and program-wise narrative reports.<br />
              Select filters, choose columns, and export in your preferred format.
            </p>
            <Link href="/dashboard/reports/builder" className="btn btn-primary">
              Open Report Builder <i className="bi bi-arrow-right ms-1" />
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
