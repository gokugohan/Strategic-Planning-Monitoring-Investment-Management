"use client";

import Link from "next/link";
import { Fragment, useEffect, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { useCan } from "@/lib/permissions";
import { errorText, num } from "@/lib/programmes";
import { useYear, withYear } from "@/lib/year";
import { SortTh, useSorted } from "@/components/SortTh";
import { YearSelect } from "@/components/YearSelect";
import { CategoryField, useDimensions } from "@/components/CategoryField";
import { recordPath } from "@/lib/recordPath";

interface ProgressRow {
  id: number;
  code: string;
  name: string;
  unit: string;
  baseline_value: string | null;
  target_value: string | null;
  target_year: number | null;
  latest_value: string | null;
  latest_period: string | null;
  older: boolean;
  progress_pct: number | null;
  disaggregations: string[];
  in_review: number;
  returned: number;
}

export default function MEPage() {
  const { t } = useI18n();
  const { can } = useCan();
  const dimensions = useDimensions();
  // An account limited to a municipality records only that municipality's values.
  const region = useAuth().user?.region_code ?? "";
  const [rows, setRows] = useState<ProgressRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [recordFor, setRecordFor] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");

  const [year, setYear] = useState(String(new Date().getFullYear()));
  const [quarter, setQuarter] = useState("");
  const [dimension, setDimension] = useState(region && "municipality");
  const [category, setCategory] = useState(region);
  const [value, setValue] = useState("");

  const [shownYear, setShownYear] = useYear();

  async function load() {
    const data = await apiFetch<ProgressRow[]>(withYear("/api/me-progress/", shownYear));
    setRows(data);
  }

  useEffect(() => {
    let current = true;
    setLoading(true);
    setFailed(false);
    setError("");
    apiFetch<ProgressRow[]>(withYear("/api/me-progress/", shownYear))
      .then((d) => current && setRows(d))
      .catch(() => current && setFailed(true))
      .finally(() => current && setLoading(false));
    return () => {
      current = false;
    };
  }, [shownYear, attempt]);

  const { sorted, sort, setSort } = useSorted(rows, {
    name: (r) => r.name,
    baseline: (r) => r.baseline_value && Number(r.baseline_value),
    target: (r) => r.target_value && Number(r.target_value),
    latest: (r) => r.latest_value && Number(r.latest_value),
    progress: (r) => r.progress_pct,
  });

  function openForm(id: number) {
    setRecordFor(recordFor === id ? null : id);
    setQuarter("");
    setDimension(region && "municipality");
    setCategory(region);
    setValue("");
    setError("");
  }

  async function submitValue(e: React.FormEvent, indicatorId: number) {
    e.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const saved = await apiFetch<{ status: string }>("/api/indicator-values/", {
        method: "POST",
        body: JSON.stringify({
          indicator: indicatorId,
          period_year: Number(year),
          period_quarter: quarter ? Number(quarter) : null,
          dimension,
          category,
          value,
        }),
      });
      setRecordFor(null);
      setNotice(
        saved.status === "pending"
          ? t("Recorded and sent for review. It counts here once it is approved.")
          : t("c.saved"),
      );
      await load();
    } catch (err) {
      setError(errorText(err, t("The value could not be recorded.")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <h1 className="h3 fw-semibold mb-3">{t("me.title")}</h1>
      <YearSelect
        year={shownYear}
        onChange={setShownYear}
        note={t("A year shows each indicator as it stood at its end, against the target of that year. Only approved values count.")}
      />
      {error && <div className="alert alert-danger py-2 small" role="alert">{error}</div>}
      {notice && <div className="alert alert-success py-2 small" role="status">{notice}</div>}

      <div className="card">
        {loading ? (
          <div className="card-body text-secondary small">{t("common.loading")}</div>
        ) : failed ? (
          <div className="card-body">
            <LoadFailed className="mb-0" text={t("Failed to load indicators.")} onRetry={() => setAttempt(attempt + 1)} />
          </div>
        ) : rows.length === 0 ? (
          <div className="card-body text-secondary small">{t("me.empty")}</div>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle mb-0">
              <thead className="table-light">
                <tr>
                  <SortTh by="name" sort={sort} onSort={setSort}>{t("me.indicator")}</SortTh>
                  <SortTh by="baseline" sort={sort} onSort={setSort}>{t("me.baseline")}</SortTh>
                  <SortTh by="target" sort={sort} onSort={setSort}>{t("me.target")}</SortTh>
                  <SortTh by="latest" sort={sort} onSort={setSort}>{t("me.latest")}</SortTh>
                  <SortTh by="progress" sort={sort} onSort={setSort} style={{ minWidth: 160 }}>{t("me.progress")}</SortTh>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((r) => (
                  <Fragment key={r.id}>
                    <tr>
                      <td>
                        <Link href={recordPath("/planning/indicators", r.id, r.name)} className="fw-medium">{r.name}</Link>
                        <span className="d-block text-secondary small">
                          {r.code} ({r.unit})
                        </span>
                        {!shownYear && r.in_review > 0 && (
                          <span className="badge badge-soft-secondary me-1">{t("Waiting for review: {n}", { n: r.in_review })}</span>
                        )}
                        {!shownYear && r.returned > 0 && (
                          <span className="badge bg-danger">{t("Returned: {n}", { n: r.returned })}</span>
                        )}
                      </td>
                      <td className="text-secondary">{num(r.baseline_value)}</td>
                      <td className="text-secondary">{num(r.target_value)}{r.target_year ? ` (${r.target_year})` : ""}</td>
                      <td className="text-secondary">
                        {num(r.latest_value)}
                        {r.latest_period ? ` (${r.latest_period})` : ""}
                        {r.older && <span className="d-block small">{t("no value for this year")}</span>}
                      </td>
                      <td>
                        <div className="d-flex align-items-center gap-2">
                          <div className="progress flex-grow-1" style={{ height: 8 }} aria-hidden="true">
                            <div
                              className="progress-bar"
                              style={{ width: `${Math.max(0, Math.min(r.progress_pct ?? 0, 100))}%` }}
                            />
                          </div>
                          <span className="small text-nowrap">{r.progress_pct === null ? "—" : `${r.progress_pct}%`}</span>
                        </div>
                      </td>
                      <td>
                        {can("indicator_value", "create") && (
                          <button className="btn btn-sm btn-outline-primary" onClick={() => openForm(r.id)}>
                            {t("me.record")}
                          </button>
                        )}
                      </td>
                    </tr>
                    {recordFor === r.id && (
                      <tr>
                        <td colSpan={6} className="bg-light">
                          <form
                            onSubmit={(e) => submitValue(e, r.id)}
                            className="row g-2 align-items-end"
                          >
                            <div className="col-auto">
                              <label htmlFor="src-year" className="form-label small mb-1">{t("me.field.year")}</label>
                              <input id="src-year"
                                type="number"
                                required
                                value={year}
                                onChange={(e) => setYear(e.target.value)}
                                className="form-control form-control-sm"
                                style={{ width: 90 }}
                              />
                            </div>
                            <div className="col-auto">
                              <label htmlFor="src-quarter" className="form-label small mb-1">{t("me.field.quarter")}</label>
                              <select id="src-quarter"
                                value={quarter}
                                onChange={(e) => setQuarter(e.target.value)}
                                className="form-select form-select-sm"
                                style={{ width: 90 }}
                              >
                                <option value="">—</option>
                                <option value="1">Q1</option>
                                <option value="2">Q2</option>
                                <option value="3">Q3</option>
                                <option value="4">Q4</option>
                              </select>
                            </div>
                            <div className="col-auto">
                              <label htmlFor="src-dimension" className="form-label small mb-1">
                                {t("me.field.dimension")}
                              </label>
                              <select id="src-dimension"
                                value={dimension}
 disabled={Boolean(region)}
                                onChange={(e) => {
                                  setDimension(e.target.value);
                                  setCategory("");
                                }}
                                className="form-select form-select-sm"
                              >
                                <option value="">{t("Total")}</option>
                                {(region ? ["municipality"] : r.disaggregations).map((d) => (
                                  <option key={d} value={d}>
                                    {t(dimensions.find((x) => x.code === d)?.label ?? d)}
                                  </option>
                                ))}
                              </select>
                            </div>
                            {dimension && (
                              <div className="col-auto">
                                <label className="form-label small mb-1" htmlFor="value-category">
                                  {t("me.field.category")}
                                </label>
                                <CategoryField
                                  id="value-category"
                                  dimensions={dimensions}
                                  dimension={dimension}
                                  value={category}
                                  onChange={setCategory}
 disabled={Boolean(region)}
                                  small
                                />
                              </div>
                            )}
                            <div className="col-auto">
                              <label htmlFor="src-value" className="form-label small mb-1">{t("me.field.value")}</label>
                              <input id="src-value"
                                type="number"
                                step="any"
                                required
                                value={value}
                                onChange={(e) => setValue(e.target.value)}
                                className="form-control form-control-sm"
                                style={{ width: 120 }}
                              />
                            </div>
                            <div className="col-auto">
                              <button
                                type="submit"
                                disabled={saving}
                                className="btn btn-sm btn-primary"
                              >
                                {saving ? t("common.loading") : t("common.save")}
                              </button>
                            </div>
                          </form>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
