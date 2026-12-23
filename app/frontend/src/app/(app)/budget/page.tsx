"use client";

import { Fragment, useEffect, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useCan } from "@/lib/permissions";
import { DataTableHeader } from "@/components/DataTableHeader";
import { ProgrammeField } from "@/components/ProgrammeField";

interface Ministry {
  id: number;
  name: string;
}

interface FundingSource {
  id: number;
  name: string;
  source_type: string;
}

interface Allocation {
  id: number;
  title: string;
  ministry_name: string;
  fiscal_year: number;
  amount: string;
  funding_source_name: string;
  proposal_code: string | null;
  spent: string;
  remaining: string;
  execution_rate: number | null;
}

function money(value: string | number): string {
  return Number(value).toLocaleString();
}

function execBarClass(rate: number | null): string {
  if (rate === null) return "bg-secondary";
  if (rate >= 90) return "bg-danger";
  if (rate >= 60) return "bg-warning";
  return "bg-success";
}

export default function BudgetPage() {
  const { can, ministryChoices, ownMinistry } = useCan();
  const canCreate = can("budget_entry", "create");
  // Opening the form preselects the user's own ministry (the only choice for
  // ministry-scoped roles).
  const toggleForm = () => {
    setShowForm((s) => !s);
    if (ministry === "" && ownMinistry !== null) setMinistry(ownMinistry);
  };
  const { t } = useI18n();
  const [allocations, setAllocations] = useState<Allocation[]>([]);
  const [ministries, setMinistries] = useState<Ministry[]>([]);
  const [sources, setSources] = useState<FundingSource[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [expenseFor, setExpenseFor] = useState<number | null>(null);

  // Pagination & Filter state
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number | "all">(10);
  const [totalCount, setTotalCount] = useState(0);

  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [filterMinistry, setFilterMinistry] = useState<number | "">("");

  // Form State
  const [title, setTitle] = useState("");
  const [ministry, setMinistry] = useState<number | "">("");
  const [fiscalYear, setFiscalYear] = useState("2026");
  const [amount, setAmount] = useState("");
  const [source, setSource] = useState<number | "">("");
  const [programme, setProgramme] = useState<number | "">("");

  const [expAmount, setExpAmount] = useState("");
  const [expDate, setExpDate] = useState("");
  const [expDesc, setExpDesc] = useState("");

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

  async function loadAllocations(p = page) {
    setLoading(true);
    try {
      const ps = pageSize === "all" ? 1000 : pageSize;
      let url = `/api/budget-allocations/?page=${p}&page_size=${ps}`;
      if (debouncedSearch) {
        url += `&search=${encodeURIComponent(debouncedSearch)}`;
      }
      if (filterMinistry !== "") {
        url += `&ministry=${filterMinistry}`;
      }
      const data = await apiFetch<Paginated<Allocation>>(url);
      setAllocations(data.results);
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
      apiFetch<Paginated<FundingSource>>("/api/funding-sources/?page_size=100").then((d) =>
        setSources(d.results),
      ),
    ]).catch(() => setError("Failed to load reference data."));
  }, []);

  useEffect(() => {
    loadAllocations(page);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, debouncedSearch, filterMinistry, pageSize]);

  async function onCreate(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (ministry === "" || source === "") {
      setError("Ministry and funding source are required.");
      return;
    }
    setSaving(true);
    try {
      await apiFetch("/api/budget-allocations/", {
        method: "POST",
        body: JSON.stringify({
          title,
          ministry,
          fiscal_year: Number(fiscalYear),
          amount,
          funding_source: source,
          program: programme === "" ? null : programme,
        }),
      });
      setTitle("");
      setMinistry("");
      setAmount("");
      setSource("");
      setProgramme("");
      setShowForm(false);
      const newLastPage = Math.ceil((totalCount + 1) / actualPageSize);
      setPage(newLastPage);
    } catch {
      setError("Failed to create allocation.");
    } finally {
      setSaving(false);
    }
  }

  async function onRecordExpense(e: React.FormEvent, allocationId: number) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      await apiFetch("/api/expenditures/", {
        method: "POST",
        body: JSON.stringify({
          allocation: allocationId,
          amount: expAmount,
          date: expDate || new Date().toISOString().slice(0, 10),
          description: expDesc,
        }),
      });
      setExpAmount("");
      setExpDate("");
      setExpDesc("");
      setExpenseFor(null);
      await loadAllocations(page);
    } catch {
      setError("Failed to record expense.");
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
        <h1 className="h3 fw-semibold mb-0">{t("budget.title")}</h1>
        {canCreate && (
          <button onClick={toggleForm} className="btn btn-primary">
            {showForm ? t("common.cancel") : t("budget.new")}
          </button>
        )}
      </div>

      {error && <div className="alert alert-danger py-2 small">{error}</div>}

      {showForm && (
        <form onSubmit={onCreate} className="card mb-4">
          <div className="card-body">
            <div className="row g-3">
              <div className="col-12 col-md-6">
                <label className="form-label">{t("budget.field.title")}</label>
                <input
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-12 col-md-6">
                <label className="form-label">{t("budget.field.ministry")}</label>
                <select
                  value={ministry}
                  onChange={(e) => setMinistry(e.target.value ? Number(e.target.value) : "")}
                  className="form-select"
                  required
                >
                  <option value="">—</option>
                  {ministryChoices("budget_entry", ministries).map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="col-6 col-md-3">
                <label className="form-label">{t("budget.field.fiscalYear")}</label>
                <input
                  type="number"
                  value={fiscalYear}
                  onChange={(e) => setFiscalYear(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-6 col-md-4">
                <label className="form-label">{t("budget.field.amount")}</label>
                <input
                  type="number"
                  step="any"
                  required
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-12 col-md-5">
                <label className="form-label">{t("budget.field.source")}</label>
                <select
                  value={source}
                  onChange={(e) => setSource(e.target.value ? Number(e.target.value) : "")}
                  className="form-select"
                  required
                >
                  <option value="">—</option>
                  {sources.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.source_type})
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-12">
                <ProgrammeField id="budget-programme" value={programme} onChange={setProgramme} />
              </div>

              <div className="col-12">
                <button type="submit" disabled={saving} className="btn btn-primary">
                  {saving ? t("common.loading") : t("budget.create")}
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
        ) : allocations.length === 0 ? (
          <div className="card-body text-secondary small">{t("budget.empty")}</div>
        ) : (
          <>
            <div className="table-responsive">
              <table className="table align-middle mb-0">
                <thead>
                  <tr>
                    <th>{t("budget.field.title")}</th>
                    <th>{t("budget.field.ministry")}</th>
                    <th>{t("budget.field.fiscalYear")}</th>
                    <th>{t("budget.field.source")}</th>
                    <th>{t("budget.field.amount")}</th>
                    <th style={{ minWidth: 180 }}>{t("budget.field.execution")}</th>
                    <th>{t("budget.field.actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {allocations.map((a) => (
                    <Fragment key={a.id}>
                      <tr>
                        <td className="fw-medium">
                          {a.title}
                          {a.proposal_code && (
                            <span className="d-block text-secondary small">{a.proposal_code}</span>
                          )}
                        </td>
                        <td className="text-secondary">{a.ministry_name}</td>
                        <td className="text-secondary">{a.fiscal_year}</td>
                        <td className="text-secondary">{a.funding_source_name}</td>
                        <td className="text-secondary">{money(a.amount)}</td>
                        <td>
                          <div className="progress" style={{ height: 18 }}>
                            <div
                              className={`progress-bar ${execBarClass(a.execution_rate)}`}
                              style={{ width: `${Math.min(a.execution_rate ?? 0, 100)}%` }}
                            >
                              {a.execution_rate ?? 0}%
                            </div>
                          </div>
                          <span className="text-secondary small">
                            {money(a.spent)} / {money(a.amount)}
                          </span>
                        </td>
                        <td>
                          {can("budget_entry", "create") && (
                            <button
                              className="btn btn-sm btn-outline-primary"
                              onClick={() => setExpenseFor(expenseFor === a.id ? null : a.id)}
                            >
                              {t("budget.recordExpense")}
                            </button>
                          )}
                        </td>
                      </tr>
                      {expenseFor === a.id && (
                        <tr>
                          <td colSpan={7} className="bg-light">
                            <form
                              onSubmit={(e) => onRecordExpense(e, a.id)}
                              className="row g-2 align-items-end"
                            >
                              <div className="col-auto">
                                <label className="form-label small mb-1">
                                  {t("budget.expense.amount")}
                                </label>
                                <input
                                  type="number"
                                  step="any"
                                  required
                                  value={expAmount}
                                  onChange={(e) => setExpAmount(e.target.value)}
                                  className="form-control form-control-sm"
                                />
                              </div>
                              <div className="col-auto">
                                <label className="form-label small mb-1">
                                  {t("budget.expense.date")}
                                </label>
                                <input
                                  type="date"
                                  value={expDate}
                                  onChange={(e) => setExpDate(e.target.value)}
                                  className="form-control form-control-sm"
                                />
                              </div>
                              <div className="col">
                                <label className="form-label small mb-1">
                                  {t("budget.expense.description")}
                                </label>
                                <input
                                  value={expDesc}
                                  onChange={(e) => setExpDesc(e.target.value)}
                                  className="form-control form-control-sm"
                                />
                              </div>
                              <div className="col-auto">
                                <button
                                  type="submit"
                                  disabled={saving}
                                  className="btn btn-sm btn-primary"
                                >
                                  {t("budget.expense.save")}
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
                <nav aria-label="Budget Allocations pagination">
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
