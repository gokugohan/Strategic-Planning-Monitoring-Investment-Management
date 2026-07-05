"use client";

import { useState } from "react";

import { apiFetch, downloadFile } from "@/lib/api";

interface BuilderState {
  reportType: string;
  framework: string;
  year: string;
  quarter: string;
  format: string;
}

const REPORT_TYPES = [
  { value: "proposals", label: "Project Proposals Summary", icon: "bi-file-earmark-text" },
  { value: "budget", label: "Budget Execution Report", icon: "bi-cash-coin" },
  { value: "indicators", label: "Indicator Progress Report", icon: "bi-graph-up" },
  { value: "planning", label: "Strategic Goals Overview", icon: "bi-diagram-3" },
];

const FRAMEWORKS = [
  { value: "", label: "All Frameworks" },
  { value: "sdp", label: "SDP 2011–2030" },
  { value: "mtp", label: "MTP 2026–2030" },
  { value: "sdg", label: "SDGs" },
  { value: "asean", label: "ASEAN" },
];

const QUARTERS = [
  { value: "", label: "Full Year" },
  { value: "1", label: "Q1 (Jan–Mar)" },
  { value: "2", label: "Q2 (Apr–Jun)" },
  { value: "3", label: "Q3 (Jul–Sep)" },
  { value: "4", label: "Q4 (Oct–Dec)" },
];

export default function ReportBuilderPage() {
  const [state, setState] = useState<BuilderState>({
    reportType: "proposals",
    framework: "",
    year: new Date().getFullYear().toString(),
    quarter: "",
    format: "xlsx",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const update = (k: keyof BuilderState, v: string) =>
    setState((s) => ({ ...s, [k]: v }));

  async function onGenerate() {
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const params = new URLSearchParams({
        fmt: state.format,
        ...(state.framework ? { framework: state.framework } : {}),
        ...(state.year ? { year: state.year } : {}),
        ...(state.quarter ? { quarter: state.quarter } : {}),
      });
      const filename = `${state.reportType}_${state.year}${state.quarter ? `_Q${state.quarter}` : ""}.${state.format}`;
      await downloadFile(`/api/reports/${state.reportType}/export/?${params.toString()}`, filename);
      setSuccess(`Report "${filename}" downloaded successfully.`);
    } catch {
      setError("Failed to generate the report. Please check your filter settings.");
    } finally {
      setBusy(false);
    }
  }

  const selected = REPORT_TYPES.find((r) => r.value === state.reportType);

  return (
    <div>
      <div className="d-flex align-items-center justify-content-between mb-4">
        <div>
          <h1 className="h3 fw-semibold mb-1">Custom Report Builder</h1>
          <p className="text-secondary small mb-0">
            Configure filters and export a tailored report in your preferred format.
          </p>
        </div>
        <a href="/dashboard/reports" className="btn btn-outline-secondary">
          <i className="bi bi-arrow-left me-1" /> Back to Reports
        </a>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="row g-4">
        {/* Step 1: Select Report Type */}
        <div className="col-12 col-xl-4">
          <div className="card h-100">
            <div className="card-header">
              <span className="fw-semibold">
                <span className="badge bg-primary rounded-circle me-2">1</span>
                Select Report Type
              </span>
            </div>
            <div className="card-body p-0">
              {REPORT_TYPES.map((rt) => (
                <button
                  key={rt.value}
                  className={`w-100 text-start p-3 border-0 border-bottom d-flex align-items-center gap-3 ${
                    state.reportType === rt.value
                      ? "bg-primary-subtle text-primary fw-semibold"
                      : "bg-transparent hover-bg-light"
                  }`}
                  style={{ cursor: "pointer" }}
                  onClick={() => update("reportType", rt.value)}
                >
                  <i className={`bi ${rt.icon} fs-5 ${state.reportType === rt.value ? "text-primary" : "text-secondary"}`} />
                  <span>{rt.label}</span>
                  {state.reportType === rt.value && (
                    <i className="bi bi-check-circle-fill text-primary ms-auto" />
                  )}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Step 2: Configure Filters */}
        <div className="col-12 col-xl-4">
          <div className="card h-100">
            <div className="card-header">
              <span className="fw-semibold">
                <span className="badge bg-primary rounded-circle me-2">2</span>
                Configure Filters
              </span>
            </div>
            <div className="card-body">
              <div className="mb-3">
                <label className="form-label fw-medium">Reporting Year</label>
                <input
                  type="number"
                  className="form-control"
                  value={state.year}
                  onChange={(e) => update("year", e.target.value)}
                  min="2020"
                  max="2035"
                />
              </div>

              <div className="mb-3">
                <label className="form-label fw-medium">Quarter (optional)</label>
                <select
                  className="form-select"
                  value={state.quarter}
                  onChange={(e) => update("quarter", e.target.value)}
                >
                  {QUARTERS.map((q) => (
                    <option key={q.value} value={q.value}>{q.label}</option>
                  ))}
                </select>
              </div>

              <div className="mb-3">
                <label className="form-label fw-medium">Framework (optional)</label>
                <select
                  className="form-select"
                  value={state.framework}
                  onChange={(e) => update("framework", e.target.value)}
                >
                  {FRAMEWORKS.map((f) => (
                    <option key={f.value} value={f.value}>{f.label}</option>
                  ))}
                </select>
              </div>
            </div>
          </div>
        </div>

        {/* Step 3: Export Format & Generate */}
        <div className="col-12 col-xl-4">
          <div className="card h-100">
            <div className="card-header">
              <span className="fw-semibold">
                <span className="badge bg-primary rounded-circle me-2">3</span>
                Export & Download
              </span>
            </div>
            <div className="card-body d-flex flex-column">
              <div className="mb-4">
                <label className="form-label fw-medium">Output Format</label>
                <div className="d-flex gap-2 flex-wrap">
                  {[
                    { value: "xlsx", label: "Excel", icon: "bi-file-earmark-spreadsheet", color: "success" },
                    { value: "csv", label: "CSV", icon: "bi-filetype-csv", color: "primary" },
                    { value: "pdf", label: "PDF", icon: "bi-file-earmark-pdf", color: "danger" },
                    { value: "json", label: "JSON", icon: "bi-filetype-json", color: "secondary" },
                  ].map((f) => (
                    <button
                      key={f.value}
                      className={`btn ${state.format === f.value ? `btn-${f.color}` : `btn-outline-${f.color}`}`}
                      onClick={() => update("format", f.value)}
                    >
                      <i className={`bi ${f.icon} me-1`} /> {f.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Summary */}
              <div className="p-3 rounded bg-light mb-4 flex-grow-1">
                <h3 className="h6 text-secondary fw-bold text-uppercase mb-2">Summary</h3>
                <div className="small d-flex flex-column gap-1">
                  <div><span className="fw-medium">Report:</span> {selected?.label}</div>
                  <div><span className="fw-medium">Period:</span> {state.year}{state.quarter ? ` Q${state.quarter}` : " (Full Year)"}</div>
                  {state.framework && (
                    <div><span className="fw-medium">Framework:</span> {FRAMEWORKS.find((f) => f.value === state.framework)?.label}</div>
                  )}
                  <div><span className="fw-medium">Format:</span> {state.format.toUpperCase()}</div>
                </div>
              </div>

              <button
                className="btn btn-primary w-100"
                onClick={onGenerate}
                disabled={busy}
              >
                {busy ? (
                  <><span className="spinner-border spinner-border-sm me-2" /> Generating...</>
                ) : (
                  <><i className="bi bi-download me-2" /> Generate & Download</>
                )}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
