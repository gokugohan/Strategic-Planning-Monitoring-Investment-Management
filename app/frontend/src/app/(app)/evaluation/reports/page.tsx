"use client";

/*
 * Reports (TOR: exports). One set of filters applies to every download:
 * the indicator sheets and programme reports for the quarterly performance
 * report, the datasets in CSV/Excel/JSON/PDF, and the public open data files.
 */

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { FilterBar, type Option } from "@/components/reports/FilterBar";
import { OpenDataPanel } from "@/components/reports/OpenDataPanel";
import { apiFetch, downloadFile } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useCan } from "@/lib/permissions";
import { ignored, query, type Filters } from "@/lib/reports";

interface ReportDef {
  key: string;
  name: string;
  description: string;
  columns: string[];
  filters: string[];
  formats: string[];
}

type Listed<T> = T[] | { results: T[] };
const rows = <T,>(d: Listed<T>) => (Array.isArray(d) ? d : d.results);

const SHEET_FILTERS = ["year", "quarter", "framework", "sector", "ministry"];
const PROGRAMME_FILTERS = ["year", "quarter"];
const FMT_ICON: Record<string, string> = {
  csv: "bi-filetype-csv",
  json: "bi-filetype-json",
  xlsx: "bi-file-earmark-spreadsheet",
  pdf: "bi-file-earmark-pdf",
};

function Ignored({ filters, supported }: { filters: Filters; supported: string[] }) {
  const { t } = useI18n();
  const list = ignored(filters, supported);
  if (!list.length) return null;
  return (
    <p className="small text-secondary mb-2">
      <i className="bi bi-info-circle me-1" aria-hidden="true" />
      {t("Not filtered by")} {list.join(", ")}.
    </p>
  );
}

export default function ReportsPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const { scope } = useCan();
  const national = Boolean(user?.has_national_scope);

  const [reports, setReports] = useState<ReportDef[]>([]);
  const [sectors, setSectors] = useState<Option[]>([]);
  const [ministries, setMinistries] = useState<Option[]>([]);
  const [programmes, setProgrammes] = useState<Option[]>([]);
  const [programme, setProgramme] = useState("");
  const [filters, setFilters] = useState<Filters>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState("");

  useEffect(() => {
    apiFetch<ReportDef[]>("/api/reports/")
      .then((all) => setReports(all.filter((r) => r.key !== "donor-report"))) // that one needs choices: the builder
      .catch(() => setFailed(true))
      .finally(() => setLoading(false));
    apiFetch<Listed<Option>>("/api/sectors/?page_size=200").then((d) => setSectors(rows(d))).catch(() => {});
    apiFetch<Listed<Option>>("/api/ministries/?page_size=200").then((d) => setMinistries(rows(d))).catch(() => {});
    apiFetch<Listed<{ id: number; title: string }>>("/api/programs/?page_size=500")
      .then((d) => setProgrammes(rows(d).map((p) => ({ id: p.id, name: p.title }))))
      .catch(() => {});
  }, []);

  const sortedProgrammes = useMemo(() => [...programmes].sort((a, b) => a.name.localeCompare(b.name)), [programmes]);

  async function download(id: string, path: string, filename: string) {
    setBusy(id);
    setError("");
    try {
      await downloadFile(path, filename);
    } catch {
      setError(t("The download failed. Check the filters and try again."));
    } finally {
      setBusy("");
    }
  }

  function spin(id: string, icon: string) {
    return busy === id ? (
      <span className="spinner-border spinner-border-sm me-1" role="status" aria-label={t("Preparing")} />
    ) : (
      <i className={`bi ${icon} me-1`} aria-hidden="true" />
    );
  }

  return (
    <div>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-1">
        <h1 className="h3 fw-semibold mb-0">{t("reports.title")}</h1>
        <Link href="/evaluation/reports/builder" className="btn btn-sm btn-outline-primary">
          <i className="bi bi-sliders me-1" aria-hidden="true" />
          {t("Report builder")}
        </Link>
      </div>
      <p className="text-secondary small mb-3">
        {t("Downloads hold only the data you may see. Each file states the filters used.")}
      </p>

      <FilterBar filters={filters} onChange={setFilters} sectors={sectors} ministries={ministries} national={national} />

      {failed && <LoadFailed text={t("Failed to load reports.")} />}
      {error && <div className="alert alert-danger py-2 small" role="alert">{error}</div>}

      <h2 className="h5 mb-3">{t("Quarterly performance report")}</h2>
      <div className="row g-3 mb-4">
        <div className="col-lg-6">
          <div className="card h-100">
            <div className="card-body d-flex flex-column">
              <h3 className="h6 mb-1">{t("Indicator sheets")}</h3>
              <p className="small text-secondary">
                {t("One page per indicator: definition, baseline, target, achievement, trend chart and breakdowns. For attaching to the quarterly report.")}
              </p>
              <Ignored filters={filters} supported={SHEET_FILTERS} />
              <div className="mt-auto">
                <button
                  type="button"
                  className="btn btn-sm btn-outline-secondary"
                  disabled={busy === "sheets"}
                  onClick={() => download("sheets", `/api/reports/indicator-sheets/?${query(filters, SHEET_FILTERS)}`, "indicator-sheets.pdf")}
                >
                  {spin("sheets", "bi-file-earmark-pdf")}
                  {t("Download PDF")}
                </button>
              </div>
            </div>
          </div>
        </div>
        <div className="col-lg-6">
          <div className="card h-100">
            <div className="card-body d-flex flex-column">
              <h3 className="h6 mb-1">{t("Programme report")}</h3>
              <p className="small text-secondary">
                {t("A programme's results chain, five years of budget and execution, and the sheet of every linked indicator.")}
              </p>
              <Ignored filters={filters} supported={PROGRAMME_FILTERS} />
              <div className="mt-auto d-flex flex-wrap gap-2">
                <label className="visually-hidden" htmlFor="programme-pick">{t("Programme")}</label>
                <select
                  id="programme-pick"
                  className="form-select form-select-sm w-auto flex-grow-1"
                  style={{ maxWidth: 360 }}
                  value={programme}
                  onChange={(e) => setProgramme(e.target.value)}
                >
                  <option value="">{t("Choose a programme…")}</option>
                  {sortedProgrammes.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
                <button
                  type="button"
                  className="btn btn-sm btn-outline-secondary"
                  disabled={!programme || busy === "programme"}
                  onClick={() =>
                    download("programme", `/api/reports/programmes/${programme}/?${query(filters, PROGRAMME_FILTERS)}`, "programme-report.pdf")
                  }
                >
                  {spin("programme", "bi-file-earmark-pdf")}
                  {t("Download PDF")}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <h2 className="h5 mb-3">{t("Datasets")}</h2>
      {loading ? (
        <p className="text-secondary small">{t("common.loading")}</p>
      ) : failed ? null : reports.length === 0 ? (
        <p className="text-secondary small">{t("reports.empty")}</p>
      ) : (
        <div className="row g-3 mb-4">
          {reports.map((r) => (
            <div key={r.key} className="col-12 col-lg-6">
              <div className="card h-100">
                <div className="card-body d-flex flex-column">
                  <h3 className="h6 mb-1">{r.name}</h3>
                  <p className="text-secondary small mb-2">{r.description}</p>
                  <p className="small text-secondary mb-2">
                    <span className="fw-medium text-body">{t("Columns:")}</span> {r.columns.join(", ")}
                  </p>
                  <Ignored filters={filters} supported={r.filters} />
                  <div className="d-flex flex-wrap gap-2 mt-auto">
                    {r.formats.map((fmt) => {
                      const id = `${r.key}:${fmt}`;
                      return (
                        <button
                          key={fmt}
                          type="button"
                          disabled={busy === id}
                          onClick={() => download(id, `/api/reports/${r.key}/export/?${query(filters, r.filters, { fmt })}`, `${r.key}.${fmt}`)}
                          className="btn btn-sm btn-outline-secondary"
                        >
                          {spin(id, FMT_ICON[fmt] ?? "bi-download")}
                          {fmt.toUpperCase()}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <OpenDataPanel canPublish={scope("indicator", "edit") === "national"} />
    </div>
  );
}
