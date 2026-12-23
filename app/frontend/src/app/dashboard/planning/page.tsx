"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useCan } from "@/lib/permissions";
import { DataTableHeader } from "@/components/DataTableHeader";

interface Ministry {
  id: number;
  name: string;
}

interface StrategicGoal {
  id: number;
  code: string;
  title: string;
  framework_display: string;
  ministry: number;
  ministry_name: string;
  status_display: string;
  target_year: number | null;
  outcome_count: number;
}

const FRAMEWORKS = [
  { value: "sdp", label: "SDP 2011–2030" },
  { value: "mtp", label: "MTP 2026–2030" },
  { value: "sdg", label: "SDGs" },
  { value: "asean", label: "ASEAN" },
];

const STATUSES = [
  { value: "draft", label: "Draft" },
  { value: "on_track", label: "On Track" },
  { value: "at_risk", label: "At Risk" },
  { value: "delayed", label: "Delayed" },
  { value: "completed", label: "Completed" },
];

export default function PlanningPage() {
  const { can, ministryChoices, ownMinistry } = useCan();
  const canCreate = can("planning", "create");
  // Opening the form preselects the user's own ministry (the only choice for
  // ministry-scoped roles).
  const toggleForm = () => {
    setShowForm((s) => !s);
    if (ministry === "" && ownMinistry !== null) setMinistry(ownMinistry);
  };
  const { t } = useI18n();
  const [goals, setGoals] = useState<StrategicGoal[]>([]);
  const [ministries, setMinistries] = useState<Ministry[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  // Pagination & Filter State
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number | "all">(10);
  const [totalCount, setTotalCount] = useState(0);

  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [filterMinistry, setFilterMinistry] = useState<number | "">("");

  // Form State
  const [title, setTitle] = useState("");
  const [code, setCode] = useState("");
  const [framework, setFramework] = useState("sdp");
  const [status, setStatus] = useState("draft");
  const [ministry, setMinistry] = useState<number | "">("");
  const [targetYear, setTargetYear] = useState("");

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

  async function loadGoals(p = page) {
    setLoading(true);
    try {
      const ps = pageSize === "all" ? 1000 : pageSize;
      let url = `/api/strategic-goals/?page=${p}&page_size=${ps}`;
      if (debouncedSearch) {
        url += `&search=${encodeURIComponent(debouncedSearch)}`;
      }
      if (filterMinistry !== "") {
        url += `&ministry=${filterMinistry}`;
      }
      const data = await apiFetch<Paginated<StrategicGoal>>(url);
      setGoals(data.results);
      setTotalCount(data.count);
    } finally {
      setLoading(false);
    }
  }

  // Initial Data Load
  useEffect(() => {
    apiFetch<Paginated<Ministry>>("/api/ministries/?page_size=100")
      .then((d) => setMinistries(d.results))
      .catch(() => setError("Failed to load ministries."));
  }, []);

  // Fetch Goals when page or filters change
  useEffect(() => {
    loadGoals(page);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, debouncedSearch, filterMinistry, pageSize]);

  async function onCreate(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (ministry === "") {
      setError("Please select a ministry.");
      return;
    }
    setSaving(true);
    try {
      await apiFetch("/api/strategic-goals/", {
        method: "POST",
        body: JSON.stringify({
          title,
          code,
          framework,
          status,
          ministry,
          target_year: targetYear ? Number(targetYear) : null,
        }),
      });
      setTitle("");
      setCode("");
      setTargetYear("");
      setMinistry("");
      setShowForm(false);
      const newLastPage = Math.ceil((totalCount + 1) / actualPageSize);
      setPage(newLastPage);
    } catch {
      setError("Failed to create strategic goal.");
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
        <h1 className="h3 fw-semibold mb-0">{t("planning.title")}</h1>
        <div className="d-flex gap-2">
          <Link href="/dashboard/planning/results-chain" className="btn btn-outline-primary">
            <i className="bi bi-diagram-3 me-1" /> Results Chain
          </Link>
          {canCreate && (
            <button
              onClick={toggleForm}
              className="btn btn-primary"
            >
              {showForm ? t("common.cancel") : t("planning.new")}
            </button>
          )}
        </div>
      </div>

      {error && <div className="alert alert-danger py-2 small">{error}</div>}

      {showForm && (
        <form onSubmit={onCreate} className="card mb-4">
          <div className="card-body">
            <div className="row g-3">
              <div className="col-12">
                <label className="form-label">{t("planning.field.title")}</label>
                <input
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="form-control"
                />
              </div>

              <div className="col-12 col-md-6">
                <label className="form-label">{t("planning.field.framework")}</label>
                <select
                  value={framework}
                  onChange={(e) => setFramework(e.target.value)}
                  className="form-select"
                >
                  {FRAMEWORKS.map((f) => (
                    <option key={f.value} value={f.value}>
                      {f.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="col-12 col-md-6">
                <label className="form-label">{t("planning.field.ministry")}</label>
                <select
                  value={ministry}
                  onChange={(e) => setMinistry(e.target.value ? Number(e.target.value) : "")}
                  className="form-select"
                  required
                >
                  <option value="">—</option>
                  {ministryChoices("planning", ministries).map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="col-12 col-md-6">
                <label className="form-label">{t("planning.field.status")}</label>
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                  className="form-select"
                >
                  {STATUSES.map((s) => (
                    <option key={s.value} value={s.value}>
                      {s.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="col-12 col-md-6">
                <label className="form-label">{t("planning.field.targetYear")}</label>
                <input
                  type="number"
                  value={targetYear}
                  onChange={(e) => setTargetYear(e.target.value)}
                  className="form-control"
                  placeholder="2030"
                />
              </div>

              <div className="col-12">
                <button type="submit" disabled={saving} className="btn btn-primary">
                  {saving ? t("common.loading") : t("planning.create")}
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
        ) : goals.length === 0 ? (
          <div className="card-body text-secondary small">{t("planning.empty")}</div>
        ) : (
          <>
            <div className="table-responsive">
              <table className="table table-hover align-middle mb-0">
                <thead>
                  <tr>
                    <th>{t("planning.field.title")}</th>
                    <th>{t("planning.field.framework")}</th>
                    <th>{t("planning.field.ministry")}</th>
                    <th>{t("planning.field.status")}</th>
                    <th>{t("planning.field.targetYear")}</th>
                  </tr>
                </thead>
                <tbody>
                  {goals.map((g) => (
                    <tr key={g.id}>
                      <td>
                        <Link href={`/dashboard/planning/goals/${g.id}`} className="fw-medium">
                          {g.title}
                        </Link>
                        {g.code && <span className="ms-2 text-secondary small">{g.code}</span>}
                      </td>
                      <td className="text-secondary">{g.framework_display}</td>
                      <td className="text-secondary">{g.ministry_name}</td>
                      <td className="text-secondary">{g.status_display}</td>
                      <td className="text-secondary">{g.target_year ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination Footer */}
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
                <nav aria-label="Strategic Goals pagination">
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
