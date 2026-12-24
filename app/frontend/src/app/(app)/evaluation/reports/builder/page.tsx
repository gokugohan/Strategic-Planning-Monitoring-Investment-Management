"use client";

/*
 * Report builder: choose a dataset, its columns and filters, look at the
 * result, save the choice and export it. The donor report has sections
 * instead of columns and needs a funding source and a year.
 */

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { FilterBar, type Option } from "@/components/reports/FilterBar";
import { apiFetch, downloadFile } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAsk } from "@/lib/ask";
import { useI18n } from "@/lib/i18n";
import { usePageName } from "@/lib/pageName";
import { errorText } from "@/lib/programmes";
import { query, type Filters } from "@/lib/reports";

interface Dataset {
  key: string;
  name: string;
  description: string;
  fields: { key: string; label: string }[];
  filters: string[];
  required: string[];
  formats: string[];
}

interface Saved {
  id: number;
  name: string;
  dataset: string;
  columns: string[];
  filters: Filters;
}

interface Part {
  title: string;
  headings: string[];
  rows: string[][];
  count: number;
}

type Listed<T> = T[] | { results: T[] };
const list = <T,>(d: Listed<T>) => (Array.isArray(d) ? d : d.results);
const DONOR = "donor-report";

export default function ReportBuilderPage() {
  const { t } = useI18n();
  const { ask } = useAsk();
  usePageName(t("Report builder"));
  const { user } = useAuth();
  const national = Boolean(user?.has_national_scope);

  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [saved, setSaved] = useState<Saved[]>([]);
  const [sectors, setSectors] = useState<Option[]>([]);
  const [ministries, setMinistries] = useState<Option[]>([]);
  const [programmes, setProgrammes] = useState<Option[]>([]);
  const [sources, setSources] = useState<Option[]>([]);

  const [key, setKey] = useState("");
  const [columns, setColumns] = useState<string[]>([]);
  const [filters, setFilters] = useState<Filters>({});
  const [name, setName] = useState("");
  const [openId, setOpenId] = useState<number | null>(null);

  const [parts, setParts] = useState<Part[] | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [failed, setFailed] = useState(false);
  const [notice, setNotice] = useState("");

  const loadSaved = useCallback(
    () => apiFetch<Listed<Saved>>("/api/saved-reports/?page_size=100").then((d) => setSaved(list(d))),
    [],
  );

  useEffect(() => {
    Promise.all([apiFetch<Dataset[]>("/api/reports/").then(setDatasets), loadSaved()]).catch(() =>
      setFailed(true),
    );
    apiFetch<Listed<Option>>("/api/sectors/?page_size=200").then((d) => setSectors(list(d))).catch(() => {});
    apiFetch<Listed<Option>>("/api/ministries/?page_size=200").then((d) => setMinistries(list(d))).catch(() => {});
    apiFetch<Listed<Option>>("/api/funding-sources/?page_size=200").then((d) => setSources(list(d))).catch(() => {});
    apiFetch<Listed<{ id: number; title: string }>>("/api/programs/?page_size=500")
      .then((d) => setProgrammes(list(d).map((p) => ({ id: p.id, name: p.title })).sort((a, b) => a.name.localeCompare(b.name))))
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const dataset = datasets.find((d) => d.key === key);
  const donor = key === DONOR;
  const missing = (dataset?.required ?? []).filter((k) => !filters[k as keyof Filters]);
  const ready = Boolean(dataset) && columns.length > 0 && missing.length === 0;
  const params = useMemo(
    () => (dataset ? query(filters, dataset.filters, { columns: columns.join(",") }) : ""),
    [dataset, filters, columns],
  );

  function choose(next: string) {
    setKey(next);
    setColumns(datasets.find((d) => d.key === next)?.fields.map((f) => f.key) ?? []);
    setFilters({});
    setName("");
    setOpenId(null);
    setParts(null);
    setNotice("");
    setError("");
  }

  function open(report: Saved) {
    const fields = datasets.find((d) => d.key === report.dataset)?.fields ?? [];
    setKey(report.dataset);
    setColumns(report.columns.length ? report.columns : fields.map((f) => f.key));
    setFilters(report.filters);
    setName(report.name);
    setOpenId(report.id);
    setParts(null);
    setNotice("");
    setError("");
  }

  function change<T>(set: (value: T) => void) {
    return (value: T) => {
      set(value);
      setParts(null);
    };
  }

  async function run(id: string, work: () => Promise<unknown>) {
    setBusy(id);
    setError("");
    setNotice("");
    try {
      await work();
    } catch (e) {
      setError(errorText(e, t("c.failed")));
    } finally {
      setBusy("");
    }
  }

  const look = () => run("preview", async () => setParts(await apiFetch<Part[]>(`/api/reports/${key}/preview/?${params}`)));

  const save = (id: number | null) =>
    run("save", async () => {
      const body = { name: name.trim(), dataset: key, columns, filters: Object.fromEntries(new URLSearchParams(query(filters, dataset!.filters))) };
      const report = await apiFetch<Saved>(id ? `/api/saved-reports/${id}/` : "/api/saved-reports/", {
        method: id ? "PATCH" : "POST",
        body: JSON.stringify(body),
      });
      setOpenId(report.id);
      await loadSaved();
      setNotice(t("Report saved."));
    });

  async function remove(report: Saved) {
    if (!(await ask({ title: t("Delete the saved report \"{name}\"?", { name: report.name }), action: t("c.delete"), danger: true }))) return;
    await run("delete", async () => {
      await apiFetch(`/api/saved-reports/${report.id}/`, { method: "DELETE" });
      if (openId === report.id) setOpenId(null);
      await loadSaved();
    });
  }

  const download = (fmt: string) =>
    run(fmt, () => {
      const title = name.trim() ? `&title=${encodeURIComponent(name.trim())}` : "";
      return downloadFile(`/api/reports/${key}/export/?${params}&fmt=${fmt}${title}`, `${key}.${fmt}`);
    });

  return (
    <div>
      <p className="small mb-2">
        <Link href="/evaluation/reports">
          <i className="bi bi-arrow-left me-1" aria-hidden="true" />
          {t("reports.title")}
        </Link>
      </p>
      <h1 className="h3 fw-semibold mb-1">{t("Report builder")}</h1>
      <p className="text-secondary small mb-3">
        {t("Choose what a report holds, save the choice and download it. A saved report keeps the choice, not the data, and always holds only what you may see.")}
      </p>

      {failed && <LoadFailed text={t("Failed to load reports.")} />}
      {error && <div className="alert alert-danger py-2 small" role="alert">{error}</div>}
      {notice && <div className="alert alert-success py-2 small" role="status">{notice}</div>}

      {saved.length > 0 && (
        <div className="card mb-4">
          <div className="card-body">
            <h2 className="h6 mb-2">{t("My saved reports")}</h2>
            <ul className="list-group list-group-flush">
              {saved.map((r) => (
                <li key={r.id} className="list-group-item bg-transparent px-0 d-flex flex-wrap align-items-center gap-2">
                  <span className="me-auto">
                    <span className={r.id === openId ? "fw-semibold" : ""}>{r.name}</span>
                    <span className="d-block small text-secondary">{datasets.find((d) => d.key === r.dataset)?.name}</span>
                  </span>
                  <button type="button" className="btn btn-sm btn-outline-secondary" aria-label={`${t("Open")}: ${r.name}`} onClick={() => open(r)}>
                    {t("Open")}
                  </button>
                  <button type="button" className="btn btn-sm btn-outline-danger" aria-label={`${t("c.delete")}: ${r.name}`} onClick={() => remove(r)}>
                    {t("c.delete")}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      <div className="card mb-4">
        <div className="card-body">
          <label className="form-label fw-medium" htmlFor="b-dataset">{t("Dataset")}</label>
          <select id="b-dataset" className="form-select" style={{ maxWidth: 480 }} value={key} onChange={(e) => choose(e.target.value)}>
            <option value="">{t("Choose a dataset…")}</option>
            {datasets.map((d) => <option key={d.key} value={d.key}>{d.name}</option>)}
          </select>
          {dataset && <p className="small text-secondary mt-2 mb-0">{dataset.description}</p>}
          {donor && (
            <p className="small text-secondary mt-1 mb-0">
              {t("This is a general layout, not the official form of any donor.")}
            </p>
          )}
          {dataset && (
            <fieldset className="mt-3">
              <legend className="form-label fw-medium fs-6 mb-2">{donor ? t("Sections") : t("Columns")}</legend>
              <div className="row g-1">
                {dataset.fields.map((f) => (
                  <div key={f.key} className="col-12 col-sm-6 col-lg-4 col-xl-3">
                    <div className="form-check">
                      <input
                        id={`col-${f.key}`}
                        type="checkbox"
                        className="form-check-input"
                        checked={columns.includes(f.key)}
                        onChange={(e) => {
                          const next = e.target.checked ? [...columns, f.key] : columns.filter((c) => c !== f.key);
                          change(setColumns)(dataset.fields.map((x) => x.key).filter((k) => next.includes(k)));
                        }}
                      />
                      <label className="form-check-label" htmlFor={`col-${f.key}`}>{f.label}</label>
                    </div>
                  </div>
                ))}
              </div>
              <div className="d-flex gap-3 mt-2">
                <button type="button" className="btn btn-link btn-sm p-0" onClick={() => change(setColumns)(dataset.fields.map((f) => f.key))}>
                  {t("Select all")}
                </button>
                <button type="button" className="btn btn-link btn-sm p-0" onClick={() => change(setColumns)([])}>
                  {t("Clear selection")}
                </button>
              </div>
            </fieldset>
          )}
        </div>
      </div>

      {dataset && (
        <>
          <FilterBar
            filters={filters}
            onChange={change(setFilters)}
            sectors={sectors}
            ministries={ministries}
            fundingSources={sources}
            programmes={programmes}
            national={national}
            supported={dataset.filters}
          />

          <div className="card mb-4">
            <div className="card-body">
              <label className="form-label fw-medium" htmlFor="b-name">{t("Report name")}</label>
              <input id="b-name" className="form-control" style={{ maxWidth: 480 }} maxLength={120} value={name} onChange={(e) => setName(e.target.value)} aria-describedby="b-name-help" />
              <p id="b-name-help" className="form-text mb-3">{t("Needed to save the report; also printed as its heading.")}</p>
              {!ready && (
                <p className="small text-secondary">
                  <i className="bi bi-info-circle me-1" aria-hidden="true" />
                  {missing.length ? t("Choose a funding source and a year first.") : t("Choose at least one column first.")}
                </p>
              )}
              <div className="d-flex flex-wrap gap-2">
                <button type="button" className="btn btn-sm btn-primary" disabled={!ready || Boolean(busy)} onClick={look}>
                  {t("Show preview")}
                </button>
                {openId && (
                  <button type="button" className="btn btn-sm btn-outline-primary" disabled={!ready || !name.trim() || Boolean(busy)} onClick={() => save(openId)}>
                    {t("Save changes")}
                  </button>
                )}
                <button type="button" className="btn btn-sm btn-outline-primary" disabled={!ready || !name.trim() || Boolean(busy)} onClick={() => save(null)}>
                  {openId ? t("Save as new") : t("Save report")}
                </button>
                {dataset.formats.map((fmt) => (
                  <button key={fmt} type="button" className="btn btn-sm btn-outline-secondary" disabled={!ready || Boolean(busy)} onClick={() => download(fmt)}>
                    <i className="bi bi-download me-1" aria-hidden="true" />
                    {fmt.toUpperCase()}
                  </button>
                ))}
                {busy && <span className="spinner-border spinner-border-sm align-self-center" role="status" aria-label={t("Preparing")} />}
              </div>
            </div>
          </div>
        </>
      )}

      {parts?.map((part) => (
        <section key={part.title} className="card mb-4">
          <div className="card-body">
            <h2 className="h6 mb-1">{part.title}</h2>
            {part.count === 0 ? (
              <p className="small text-secondary mb-0">{t("No data matches these filters.")}</p>
            ) : (
              <>
                <p className="small text-secondary">{t("Showing {a} of {b} rows", { a: part.rows.length, b: part.count })}</p>
                <div className="table-responsive" tabIndex={0} role="region" aria-label={part.title}>
                  <table className="table table-sm align-middle mb-0">
                    <thead>
                      <tr>{part.headings.map((h, i) => <th key={i} scope="col">{h}</th>)}</tr>
                    </thead>
                    <tbody>
                      {part.rows.map((row, i) => (
                        <tr key={i}>{row.map((cell, j) => <td key={j}>{cell || "–"}</td>)}</tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        </section>
      ))}
    </div>
  );
}
