"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError, apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useCan } from "@/lib/permissions";
import { DataTableHeader } from "@/components/DataTableHeader";
import { ProgrammeField } from "@/components/ProgrammeField";

interface Ministry {
  id: number;
  name: string;
}

interface Goal {
  id: number;
  title: string;
}

interface Dimension {
  code: string;
  label: string;
}

interface Indicator {
  id: number;
  code: string;
  name: string;
  unit: string;
  frequency_display: string;
  direction_display: string;
  ministry_name: string;
  goal_title: string | null;
  baseline_value: string | null;
  baseline_year: number | null;
  target_value: string | null;
  target_year: number | null;
  disaggregations: string[];
}

const FREQUENCIES = [
  { value: "annual", label: "Annual" },
  { value: "semiannual", label: "Semi-annual" },
  { value: "quarterly", label: "Quarterly" },
  { value: "monthly", label: "Monthly" },
];

const DIRECTIONS = [
  { value: "increase", label: "Higher is better" },
  { value: "decrease", label: "Lower is better" },
  { value: "neutral", label: "Neutral / track only" },
];

export default function IndicatorsPage() {
  const { can, ministryChoices, ownMinistry } = useCan();
  const canCreate = can("indicator", "create");
  // Opening the form preselects the user's own ministry (the only choice for
  // ministry-scoped roles).
  const toggleForm = () => {
    setShowForm((s) => !s);
    if (ministry === "" && ownMinistry !== null) setMinistry(ownMinistry);
  };
  const { t } = useI18n();
  const [indicators, setIndicators] = useState<Indicator[]>([]);
  const [ministries, setMinistries] = useState<Ministry[]>([]);
  const [goals, setGoals] = useState<Goal[]>([]);
  const [dimensions, setDimensions] = useState<Dimension[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  // Pagination & Filter state
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number | "all">(10);
  const [totalCount, setTotalCount] = useState(0);

  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [filterMinistry, setFilterMinistry] = useState<number | "">("");

  // Form State
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [unit, setUnit] = useState("");
  const [frequency, setFrequency] = useState("annual");
  const [direction, setDirection] = useState("increase");
  const [ministry, setMinistry] = useState<number | "">("");
  const [goal, setGoal] = useState<number | "">("");
  const [programme, setProgramme] = useState<number | "">("");
  const [baselineValue, setBaselineValue] = useState("");
  const [baselineYear, setBaselineYear] = useState("");
  const [targetValue, setTargetValue] = useState("");
  const [targetYear, setTargetYear] = useState("");
  const [validMin, setValidMin] = useState("");
  const [validMax, setValidMax] = useState("");
  const [disaggregations, setDisaggregations] = useState<string[]>([]);

  const actualPageSize = pageSize === "all" ? 1000 : pageSize;
  const totalPages = Math.ceil(totalCount / actualPageSize);

  // Debounce search
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(searchQuery);
    }, 300);
    return () => clearTimeout(handler);
  }, [searchQuery]);

  // Reset page when filters change
  useEffect(() => {
    setPage(1);
  }, [debouncedSearch, filterMinistry, pageSize]);

  async function loadIndicators(p = page) {
    setLoading(true);
    try {
      const ps = pageSize === "all" ? 1000 : pageSize;
      let url = `/api/indicators/?page=${p}&page_size=${ps}`;
      if (debouncedSearch) {
        url += `&search=${encodeURIComponent(debouncedSearch)}`;
      }
      if (filterMinistry !== "") {
        url += `&ministry=${filterMinistry}`;
      }
      const data = await apiFetch<Paginated<Indicator>>(url);
      setIndicators(data.results);
      setTotalCount(data.count);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    Promise.all([
      apiFetch<Paginated<Ministry>>("/api/ministries/?page_size=100").then((d) =>
        setMinistries(d.results),
      ),
      apiFetch<Paginated<Goal>>("/api/strategic-goals/?page_size=100").then((d) =>
        setGoals(d.results),
      ),
      apiFetch<Dimension[]>("/api/disaggregation-dimensions/").then(setDimensions),
    ]).catch(() => setError("Failed to load reference data."));
  }, []);

  useEffect(() => {
    loadIndicators(page);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, debouncedSearch, filterMinistry, pageSize]);

  function toggleDimension(codeValue: string) {
    setDisaggregations((prev) =>
      prev.includes(codeValue)
        ? prev.filter((c) => c !== codeValue)
        : [...prev, codeValue],
    );
  }

  async function onCreate(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (ministry === "") {
      setError("Please select a ministry.");
      return;
    }
    setSaving(true);
    try {
      await apiFetch("/api/indicators/", {
        method: "POST",
        body: JSON.stringify({
          code,
          name,
          unit,
          frequency,
          direction,
          ministry,
          goal: goal === "" ? null : goal,
          program: programme === "" ? null : programme,
          baseline_value: baselineValue || null,
          baseline_year: baselineYear ? Number(baselineYear) : null,
          target_value: targetValue || null,
          target_year: targetYear ? Number(targetYear) : null,
          valid_min: validMin === "" ? null : validMin,
          valid_max: validMax === "" ? null : validMax,
          disaggregations,
        }),
      });
      setCode("");
      setName("");
      setUnit("");
      setBaselineValue("");
      setBaselineYear("");
      setTargetValue("");
      setTargetYear("");
      setValidMin("");
      setValidMax("");
      setGoal("");
      setProgramme("");
      setMinistry("");
      setDisaggregations([]);
      setShowForm(false);
      const newLastPage = Math.ceil((totalCount + 1) / actualPageSize);
      setPage(newLastPage);
    } catch (err) {
      const fields =
        err instanceof ApiError && err.data && typeof err.data === "object"
          ? Object.values(err.data as Record<string, unknown>).flat().filter((m) => typeof m === "string")
          : [];
      setError(fields.length ? fields.join(" ") : "Failed to create indicator (check the code is unique).");
    } finally {
      setSaving(false);
    }
  }

  function getPageNumbers(): (number | "...")[] {
    const pages: (number | "...")[] = [];
    if (totalPages <= 7) {
      for (let i = 1; i <= totalPages; i++) pages.push(i);
    } else {
      pages.push(1);
      if (page > 3) pages.push("...");
      for (let i = Math.max(2, page - 1); i <= Math.min(totalPages - 1, page + 1); i++) {
        pages.push(i);
      }
      if (page < totalPages - 2) pages.push("...");
      pages.push(totalPages);
    }
    return pages;
  }

  return (
    <div>
      <div className="d-flex align-items-center justify-content-between mb-4">
        <h1 className="h3 fw-semibold mb-0">{t("indicators.title")}</h1>
        {canCreate && (
          <button onClick={toggleForm} className="btn btn-primary">
            {showForm ? t("common.cancel") : t("indicators.new")}
          </button>
        )}
      </div>

      {error && <div className="alert alert-danger py-2 small">{error}</div>}

      {showForm && (
        <form onSubmit={onCreate} className="card mb-4">
          <div className="card-body">
            <div className="row g-3">
              <div className="col-12 col-md-4">
                <label className="form-label">{t("indicators.field.code")}</label>
                <input
                  required
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  className="form-control"
                  placeholder="IND-XXX"
                />
              </div>
              <div className="col-12 col-md-8">
                <label className="form-label">{t("indicators.field.name")}</label>
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="form-control"
                />
              </div>

              <div className="col-6 col-md-3">
                <label className="form-label">{t("indicators.field.unit")}</label>
                <input
                  required
                  value={unit}
                  onChange={(e) => setUnit(e.target.value)}
                  className="form-control"
                  placeholder="%"
                />
              </div>
              <div className="col-6 col-md-3">
                <label className="form-label">{t("indicators.field.frequency")}</label>
                <select
                  value={frequency}
                  onChange={(e) => setFrequency(e.target.value)}
                  className="form-select"
                >
                  {FREQUENCIES.map((f) => (
                    <option key={f.value} value={f.value}>
                      {f.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-12 col-md-6">
                <label className="form-label">{t("indicators.field.direction")}</label>
                <select
                  value={direction}
                  onChange={(e) => setDirection(e.target.value)}
                  className="form-select"
                >
                  {DIRECTIONS.map((d) => (
                    <option key={d.value} value={d.value}>
                      {d.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="col-12 col-md-6">
                <label className="form-label">{t("indicators.field.ministry")}</label>
                <select
                  value={ministry}
                  onChange={(e) => setMinistry(e.target.value ? Number(e.target.value) : "")}
                  className="form-select"
                  required
                >
                  <option value="">—</option>
                  {ministryChoices("indicator", ministries).map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-12 col-md-6">
                <label className="form-label">{t("indicators.field.goal")}</label>
                <select
                  value={goal}
                  onChange={(e) => setGoal(e.target.value ? Number(e.target.value) : "")}
                  className="form-select"
                >
                  <option value="">—</option>
                  {goals.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.title}
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-12">
                <ProgrammeField id="ind-programme" value={programme} onChange={setProgramme} />
              </div>

              <div className="col-6 col-md-3">
                <label className="form-label">{t("indicators.field.baseline")}</label>
                <input
                  type="number"
                  step="any"
                  value={baselineValue}
                  onChange={(e) => setBaselineValue(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-6 col-md-3">
                <label className="form-label">{t("indicators.field.baseline")} yr</label>
                <input
                  type="number"
                  value={baselineYear}
                  onChange={(e) => setBaselineYear(e.target.value)}
                  className="form-control"
                  placeholder="2024"
                />
              </div>
              <div className="col-6 col-md-3">
                <label className="form-label">{t("indicators.field.target")}</label>
                <input
                  type="number"
                  step="any"
                  value={targetValue}
                  onChange={(e) => setTargetValue(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-6 col-md-3">
                <label className="form-label">{t("indicators.field.target")} yr</label>
                <input
                  type="number"
                  value={targetYear}
                  onChange={(e) => setTargetYear(e.target.value)}
                  className="form-control"
                  placeholder="2030"
                />
              </div>
              <div className="col-6 col-md-3">
                <label className="form-label" htmlFor="ind-valid-min">Valid minimum</label>
                <input
                  id="ind-valid-min"
                  type="number"
                  step="any"
                  value={validMin}
                  onChange={(e) => setValidMin(e.target.value)}
                  className="form-control"
                  placeholder={unit === "%" ? "0" : "No limit"}
                />
              </div>
              <div className="col-6 col-md-3">
                <label className="form-label" htmlFor="ind-valid-max">Valid maximum</label>
                <input
                  id="ind-valid-max"
                  type="number"
                  step="any"
                  value={validMax}
                  onChange={(e) => setValidMax(e.target.value)}
                  className="form-control"
                  placeholder={unit === "%" ? "100" : "No limit"}
                />
                <div className="form-text">Recorded values outside this range are rejected.</div>
              </div>

              <div className="col-12">
                <label className="form-label d-block">
                  {t("indicators.field.disaggregation")}
                </label>
                <div className="d-flex flex-wrap gap-3">
                  {dimensions.map((d) => (
                    <div key={d.code} className="form-check">
                      <input
                        className="form-check-input"
                        type="checkbox"
                        id={`dim-${d.code}`}
                        checked={disaggregations.includes(d.code)}
                        onChange={() => toggleDimension(d.code)}
                      />
                      <label className="form-check-label" htmlFor={`dim-${d.code}`}>
                        {d.label}
                      </label>
                    </div>
                  ))}
                </div>
              </div>

              <div className="col-12">
                <button type="submit" disabled={saving} className="btn btn-primary">
                  {saving ? t("common.loading") : t("indicators.create")}
                </button>
              </div>
            </div>
          </div>
        </form>
      )}

      <div className="card">
        <div className="card-body pb-0 border-bottom">
          <DataTableHeader
            pageSize={pageSize}
            onPageSizeChange={setPageSize}
            search={searchQuery}
            onSearchChange={setSearchQuery}
          >
            <div className="d-flex align-items-center">
              <span className="me-2 text-secondary small text-nowrap">Ministry:</span>
              <select
                className="form-select form-select-sm"
                value={filterMinistry}
                onChange={(e) => setFilterMinistry(e.target.value ? Number(e.target.value) : "")}
              >
                <option value="">All Ministries</option>
                {ministries.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
            </div>
          </DataTableHeader>
        </div>

        {loading ? (
          <div className="card-body d-flex align-items-center gap-2 text-secondary small">
            <div className="spinner-border spinner-border-sm" role="status" />
            {t("common.loading")}
          </div>
        ) : indicators.length === 0 ? (
          <div className="card-body text-secondary small">{t("indicators.empty")}</div>
        ) : (
          <>
            <div className="table-responsive">
              <table className="table align-middle mb-0">
                <thead>
                  <tr>
                    <th>{t("indicators.field.code")}</th>
                    <th>{t("indicators.field.name")}</th>
                    <th>{t("indicators.field.unit")}</th>
                    <th>{t("indicators.field.baseline")} → {t("indicators.field.target")}</th>
                    <th>{t("indicators.field.frequency")}</th>
                    <th>{t("indicators.field.ministry")}</th>
                  </tr>
                </thead>
                <tbody>
                  {indicators.map((i) => (
                    <tr key={i.id}>
                      <td className="text-nowrap fw-medium">{i.code}</td>
                      <td>
                        <Link href={`/dashboard/indicators/${i.id}`}>{i.name}</Link>
                        {i.goal_title && (
                          <span className="d-block text-secondary small">{i.goal_title}</span>
                        )}
                      </td>
                      <td className="text-secondary">{i.unit}</td>
                      <td className="text-secondary">
                        {i.baseline_value ?? "—"}
                        {i.baseline_year ? ` (${i.baseline_year})` : ""} →{" "}
                        {i.target_value ?? "—"}
                        {i.target_year ? ` (${i.target_year})` : ""}
                      </td>
                      <td className="text-secondary">{i.frequency_display}</td>
                      <td className="text-secondary">{i.ministry_name}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            
            <div className="card-footer d-flex flex-column flex-md-row align-items-center justify-content-between py-3 px-4">
              <small className="text-secondary mb-2 mb-md-0">
                Showing{" "}
                <strong>
                  {totalCount === 0 ? 0 : (page - 1) * actualPageSize + 1}
                  –
                  {Math.min(page * actualPageSize, totalCount)}
                </strong>{" "}
                of <strong>{totalCount}</strong> results
              </small>

              {totalPages > 1 && (
                <nav aria-label="Indicators pagination">
                  <ul className="pagination pagination-sm mb-0">
                    <li className={`page-item ${page === 1 ? "disabled" : ""}`}>
                      <button
                        className="page-link"
                        onClick={() => setPage((p) => p - 1)}
                        disabled={page === 1}
                        aria-label="Previous"
                      >
                        <i className="bi bi-chevron-left" />
                      </button>
                    </li>

                    {getPageNumbers().map((p, i) =>
                      p === "..." ? (
                        <li key={`ellipsis-${i}`} className="page-item disabled">
                          <span className="page-link">…</span>
                        </li>
                      ) : (
                        <li key={p} className={`page-item ${page === p ? "active" : ""}`}>
                          <button
                            className="page-link"
                            onClick={() => setPage(p as number)}
                          >
                            {p}
                          </button>
                        </li>
                      )
                    )}

                    <li className={`page-item ${page === totalPages ? "disabled" : ""}`}>
                      <button
                        className="page-link"
                        onClick={() => setPage((p) => p + 1)}
                        disabled={page === totalPages}
                        aria-label="Next"
                      >
                        <i className="bi bi-chevron-right" />
                      </button>
                    </li>
                  </ul>
                </nav>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
