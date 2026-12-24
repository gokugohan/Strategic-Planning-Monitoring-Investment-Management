"use client";

import { useEffect, useState, type FormEvent } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { AUDIT_ACTIONS, AuditTable, type AuditEntry } from "@/components/AuditTable";
import { Pager } from "@/components/Pager";
import { apiFetch, downloadFile, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

const PAGE_SIZE = 50;
const EMPTY = { search: "", action: "", date_from: "", date_to: "" };

export default function AuditPage() {
  const { t } = useI18n();
  const [form, setForm] = useState(EMPTY);
  const [filters, setFilters] = useState(EMPTY);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Paginated<AuditEntry> | null>(null);
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState(false);

  const chosen = Object.entries(filters).filter(([, value]) => value);
  const query = new URLSearchParams(chosen).toString();

  useEffect(() => {
    let current = true;
    setError("");
    apiFetch<Paginated<AuditEntry>>(`/api/audit-logs/?page=${page}&page_size=${PAGE_SIZE}&${query}`)
      .then((d) => current && setData(d))
      .catch(() => current && setError("c.loadFailed"));
    return () => {
      current = false;
    };
  }, [page, query]);

  function apply(e: FormEvent) {
    e.preventDefault();
    setPage(1);
    setFilters(form);
  }

  async function exportCsv() {
    setExporting(true);
    setError("");
    try {
      await downloadFile(`/api/audit-logs/export/?${query}`, "audit-log.csv");
    } catch {
      setError("c.failed");
    } finally {
      setExporting(false);
    }
  }

  return (
    <div>
      <div className="d-flex flex-wrap align-items-start justify-content-between gap-2 mb-3">
        <div>
          <h1 className="h3 mb-1">{t("Audit log")}</h1>
          <p className="text-secondary mb-0">
            {t("Who did what and when. Entries cannot be changed or removed.")}
          </p>
        </div>
        <button type="button" className="btn btn-outline-secondary" disabled={exporting} onClick={exportCsv}>
          <i className="bi bi-download me-2" aria-hidden />
          {t("Export (CSV)")}
        </button>
      </div>

      <form className="card mb-3" onSubmit={apply} data-filter>
        <div className="card-body row g-2 align-items-end">
          <div className="col-12 col-lg-4">
            <label className="form-label" htmlFor="audit-search">{t("Person, record, IP address or reason")}</label>
            <input
              id="audit-search"
              type="search"
              className="form-control"
              value={form.search}
              onChange={(e) => setForm({ ...form, search: e.target.value })}
            />
          </div>
          <div className="col-12 col-sm-4 col-lg-2">
            <label className="form-label" htmlFor="audit-action">{t("Action")}</label>
            <select
              id="audit-action"
              className="form-select"
              value={form.action}
              onChange={(e) => setForm({ ...form, action: e.target.value })}
            >
              <option value="">{t("c.all")}</option>
              {Object.entries(AUDIT_ACTIONS).map(([code, label]) => (
                <option key={code} value={code}>{t(label)}</option>
              ))}
            </select>
          </div>
          <div className="col-6 col-sm-4 col-lg-2">
            <label className="form-label" htmlFor="audit-from">{t("From")}</label>
            <input
              id="audit-from"
              type="date"
              className="form-control"
              value={form.date_from}
              max={form.date_to || undefined}
              onChange={(e) => setForm({ ...form, date_from: e.target.value })}
            />
          </div>
          <div className="col-6 col-sm-4 col-lg-2">
            <label className="form-label" htmlFor="audit-to">{t("To")}</label>
            <input
              id="audit-to"
              type="date"
              className="form-control"
              value={form.date_to}
              min={form.date_from || undefined}
              onChange={(e) => setForm({ ...form, date_to: e.target.value })}
            />
          </div>
          <div className="col-12 col-lg-2 d-flex gap-2">
            <button type="submit" className="btn btn-primary">{t("c.filter")}</button>
            {!!chosen.length && (
              <button
                type="button"
                className="btn btn-outline-secondary"
                onClick={() => {
                  setForm(EMPTY);
                  setFilters(EMPTY);
                  setPage(1);
                }}
              >
                {t("c.clear")}
              </button>
            )}
          </div>
        </div>
      </form>

      {error === "c.loadFailed" && <LoadFailed />}
      {error && error !== "c.loadFailed" && <div className="alert alert-danger" role="alert">{t(error)}</div>}
      <div className="card">
        {!data && !error && <div className="card-body text-secondary">{t("c.loading")}</div>}
        {data?.count === 0 && <div className="card-body text-secondary">{t("c.nothingFound")}</div>}
        {!!data?.count && (
          <>
            <AuditTable entries={data.results} />
            <div className="card-footer">
              <Pager page={page} pageSize={PAGE_SIZE} total={data.count} onPage={setPage} />
            </div>
          </>
        )}
      </div>
    </div>
  );
}
