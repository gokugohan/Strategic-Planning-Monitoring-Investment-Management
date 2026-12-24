"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";
import { useCan } from "@/lib/permissions";
import { DataTableHeader } from "@/components/DataTableHeader";
import { PlanStatusChip } from "@/components/goals/PlanStatusChip";
import { LoadFailed } from "@/components/LoadFailed";
import { Pager } from "@/components/Pager";
import { ordering, SortTh, type Sort } from "@/components/SortTh";
import { recordPath } from "@/lib/recordPath";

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
  status: string;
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
  const [sort, setSort] = useState<Sort>("");
  const [failed, setFailed] = useState(false);

  // Form State
  const [title, setTitle] = useState("");
  const [code, setCode] = useState("");
  const [framework, setFramework] = useState("sdp");
  const [status, setStatus] = useState("draft");
  const [ministry, setMinistry] = useState<number | "">("");
  const [targetYear, setTargetYear] = useState("");

  const actualPageSize = pageSize === "all" ? 1000 : pageSize;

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
  }, [debouncedSearch, filterMinistry, pageSize, sort]);

  const request = useRef(0); // a slow answer for an earlier choice is dropped

  async function loadGoals(p = page) {
    const mine = ++request.current;
    setLoading(true);
    setFailed(false);
    try {
      const ps = pageSize === "all" ? 1000 : pageSize;
      let url = `/api/strategic-goals/?page=${p}&page_size=${ps}${ordering(sort)}`;
      if (debouncedSearch) {
        url += `&search=${encodeURIComponent(debouncedSearch)}`;
      }
      if (filterMinistry !== "") {
        url += `&ministry=${filterMinistry}`;
      }
      const data = await apiFetch<Paginated<StrategicGoal>>(url);
      if (mine !== request.current) return;
      setGoals(data.results);
      setTotalCount(data.count);
    } catch {
      if (mine === request.current) setFailed(true);
    } finally {
      if (mine === request.current) setLoading(false);
    }
  }

  // Initial Data Load
  useEffect(() => {
    apiFetch<Paginated<Ministry>>("/api/ministries/?page_size=100")
      .then((d) => setMinistries(d.results))
      .catch(() => setError(t("Failed to load ministries.")));
  }, []);

  // Fetch Goals when page or filters change
  useEffect(() => {
    loadGoals(page);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, debouncedSearch, filterMinistry, pageSize, sort]);

  async function onCreate(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (ministry === "") {
      setError(t("Please select a ministry."));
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
    } catch (err) {
      setError(errorText(err, t("Failed to create strategic goal.")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="d-flex flex-wrap gap-2 align-items-center justify-content-between mb-4">
        <h1 className="h3 fw-semibold mb-0">{t("planning.title")}</h1>
        <div className="d-flex gap-2">
          <Link href="/planning/results-chain" className="btn btn-outline-primary">
            <i className="bi bi-diagram-3 me-1" /> {t("Results chain")}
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

      {error && <div className="alert alert-danger py-2 small" role="alert">{error}</div>}

      {showForm && (
        <form onSubmit={onCreate} className="card mb-4">
          <div className="card-body">
            <div className="row g-3">
              <div className="col-12">
                <label htmlFor="src-title" className="form-label">{t("planning.field.title")}</label>
                <input id="src-title"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="form-control"
                />
              </div>

              <div className="col-12 col-md-6">
                <label htmlFor="src-framework" className="form-label">{t("planning.field.framework")}</label>
                <select id="src-framework"
                  value={framework}
                  onChange={(e) => setFramework(e.target.value)}
                  className="form-select"
                >
                  {FRAMEWORKS.map((f) => (
                    <option key={f.value} value={f.value}>
                      {t(f.label)}
                    </option>
                  ))}
                </select>
              </div>

              <div className="col-12 col-md-6">
                <label htmlFor="src-ministry" className="form-label">{t("planning.field.ministry")}</label>
                <select id="src-ministry"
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
                <label htmlFor="src-status" className="form-label">{t("planning.field.status")}</label>
                <select id="src-status"
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                  className="form-select"
                >
                  {STATUSES.map((s) => (
                    <option key={s.value} value={s.value}>
                      {t(s.label)}
                    </option>
                  ))}
                </select>
              </div>

              <div className="col-12 col-md-6">
                <label htmlFor="src-targetyear" className="form-label">{t("planning.field.targetYear")}</label>
                <input id="src-targetyear"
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
              <span className="me-2 text-secondary small text-nowrap">{t("Ministry:")}</span>
              <select aria-label={t("Ministry")}
                className="form-select form-select-sm"
                value={filterMinistry}
                onChange={(e) => setFilterMinistry(e.target.value ? Number(e.target.value) : "")}
              >
                <option value="">{t("All Ministries")}</option>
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
        ) : failed ? (
          <div className="card-body">
            <LoadFailed className="mb-0" onRetry={() => loadGoals(page)} />
          </div>
        ) : goals.length === 0 ? (
          <div className="card-body text-secondary small">{t("planning.empty")}</div>
        ) : (
          <>
            <div className="table-responsive">
              <table className="table table-hover align-middle mb-0">
                <thead>
                  <tr>
                    <SortTh by="title" sort={sort} onSort={setSort}>{t("planning.field.title")}</SortTh>
                    <SortTh by="framework" sort={sort} onSort={setSort}>{t("planning.field.framework")}</SortTh>
                    <SortTh by="ministry__name" sort={sort} onSort={setSort}>{t("planning.field.ministry")}</SortTh>
                    <SortTh by="status" sort={sort} onSort={setSort}>{t("planning.field.status")}</SortTh>
                    <SortTh by="target_year" sort={sort} onSort={setSort}>{t("planning.field.targetYear")}</SortTh>
                  </tr>
                </thead>
                <tbody>
                  {goals.map((g) => (
                    <tr key={g.id}>
                      <td>
                        <Link href={recordPath("/planning/goals", g.id, g.title)} className="fw-medium">
                          {g.title}
                        </Link>
                        {g.code && <span className="ms-2 text-secondary small">{g.code}</span>}
                      </td>
                      <td className="text-secondary">{t(g.framework_display)}</td>
                      <td className="text-secondary">{g.ministry_name}</td>
                      <td><PlanStatusChip status={g.status} label={g.status_display} /></td>
                      <td className="text-secondary">{g.target_year ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination Footer */}
            <div className="card-footer">
              <Pager page={page} pageSize={actualPageSize} total={totalCount} onPage={setPage} />
            </div>
          </>
        )}
      </div>
    </div>
  );
}
