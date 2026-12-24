"use client";

import { Fragment, useEffect, useRef, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText, usd as money } from "@/lib/programmes";
import { useCan } from "@/lib/permissions";
import { useYear, withYear } from "@/lib/year";
import { Commitments, useCommitments } from "@/components/Commitments";
import { DataTableHeader } from "@/components/DataTableHeader";
import { LoadFailed } from "@/components/LoadFailed";
import { Pager } from "@/components/Pager";
import { ProgrammeField } from "@/components/ProgrammeField";
import { ResourceManager } from "@/components/ResourceManager";
import { ordering, SortTh, type Sort } from "@/components/SortTh";
import { YearSelect } from "@/components/YearSelect";

interface Ministry {
  id: number;
  name: string;
}

interface FundingSource {
  id: number;
  name: string;
  source_type: string;
}

interface Proposal {
  id: number;
  code: string;
  title: string;
  ministry: number;
  estimated_cost: string | null;
  is_approved: boolean;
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
  committed: string;
  remaining: string;
  execution_rate: number | null;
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
  // The budget line that is open below its row, and what is shown there.
  const [openLine, setOpenLine] = useState<{ id: number; view: "expense" | "commitments" } | null>(null);
  const { commitments, failed: commitmentsFailed, reload: reloadCommitments } = useCommitments(openLine?.id ?? null);
  const toggleLine = (id: number, view: "expense" | "commitments") => {
    setError("");
    setExpCommitment("");
    setOpenLine((now) => (now?.id === id && now.view === view ? null : { id, view }));
  };

  // Pagination & Filter state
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
  const [ministry, setMinistry] = useState<number | "">("");
  const [fiscalYear, setFiscalYear] = useState(String(new Date().getFullYear()));
  const [amount, setAmount] = useState("");
  const [source, setSource] = useState<number | "">("");
  const [programme, setProgramme] = useState<number | "">("");

  const [year, setYear] = useYear();
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [proposal, setProposal] = useState<number | "">("");
  const [tab, setTab] = useState<"allocations" | "ceilings">("allocations");

  const [expAmount, setExpAmount] = useState("");
  const [expDate, setExpDate] = useState("");
  const [expDesc, setExpDesc] = useState("");
  const [expCommitment, setExpCommitment] = useState("");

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
  }, [debouncedSearch, filterMinistry, pageSize, year, sort]);

  const request = useRef(0); // a slow answer for an earlier choice is dropped

  async function loadAllocations(p = page) {
    const mine = ++request.current;
    setLoading(true);
    setFailed(false);
    try {
      const ps = pageSize === "all" ? 1000 : pageSize;
      let url = `/api/budget-allocations/?page=${p}&page_size=${ps}${ordering(sort)}`;
      if (debouncedSearch) {
        url += `&search=${encodeURIComponent(debouncedSearch)}`;
      }
      if (filterMinistry !== "") {
        url += `&ministry=${filterMinistry}`;
      }
      url = withYear(url, year, "fiscal_year");
      const data = await apiFetch<Paginated<Allocation>>(url);
      if (mine !== request.current) return;
      setAllocations(data.results);
      setTotalCount(data.count);
    } catch {
      if (mine === request.current) setFailed(true);
    } finally {
      if (mine === request.current) setLoading(false);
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
    ]).catch(() => setError(t("Failed to load reference data.")));
  }, []);

  useEffect(() => {
    loadAllocations(page);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, debouncedSearch, filterMinistry, pageSize, year, sort]);

  // Only approved proposals can receive a budget.
  useEffect(() => {
    if (!showForm) return;
    apiFetch<Paginated<Proposal>>("/api/project-proposals/?page_size=1000")
      .then((d) => setProposals(d.results.filter((p) => p.is_approved)))
      .catch(() => setProposals([]));
  }, [showForm]);

  function chooseProposal(id: number | "") {
    setProposal(id);
    const chosen = proposals.find((p) => p.id === id);
    if (!chosen) return;
    setTitle((now) => now || chosen.title);
    setAmount((now) => now || String(Number(chosen.estimated_cost ?? "") || ""));
  }

  async function onCreate(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (ministry === "" || source === "") {
      setError(t("Ministry and funding source are required."));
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
          proposal: proposal === "" ? null : proposal,
        }),
      });
      setTitle("");
      setMinistry("");
      setAmount("");
      setSource("");
      setProgramme("");
      setProposal("");
      setShowForm(false);
      const newLastPage = Math.ceil((totalCount + 1) / actualPageSize);
      setPage(newLastPage);
    } catch (err) {
      setError(errorText(err, t("Failed to create allocation.")));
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
          commitment: expCommitment ? Number(expCommitment) : null,
        }),
      });
      setExpAmount("");
      setExpDate("");
      setExpDesc("");
      setOpenLine(null);
      await loadAllocations(page);
    } catch (err) {
      setError(errorText(err, t("Failed to record expense.")));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="d-flex flex-wrap gap-2 align-items-center justify-content-between mb-3">
        <h1 className="h3 fw-semibold mb-0">{t("budget.title")}</h1>
        {canCreate && tab === "allocations" && (
          <button onClick={toggleForm} className="btn btn-primary">
            {showForm ? t("common.cancel") : t("budget.new")}
          </button>
        )}
      </div>

      {error && <div className="alert alert-danger py-2 small" role="alert">{error}</div>}

      <YearSelect
        year={year}
        onChange={(next) => {
          setPage(1);
          setYear(next);
        }}
        note={t("A year shows the budget, commitments and expenses of that fiscal year only.")}
      />

      <ul className="nav nav-pills gap-1 mb-3">
        {(["allocations", "ceilings"] as const).map((key) => (
          <li key={key} className="nav-item">
            <button
              type="button"
              className={`nav-link ${tab === key ? "active" : ""}`}
              aria-current={tab === key ? "page" : undefined}
              onClick={() => {
                setTab(key);
                setError("");
              }}
            >
              {key === "allocations" ? t("Allocations") : t("Ministry ceilings")}
            </button>
          </li>
        ))}
      </ul>

      {tab === "ceilings" && (
        <ResourceManager
          title={t("Ministry ceilings")}
          subtitle={t("The most a ministry can be allocated in a year. Allocations above it are refused.")}
          endpoint="/api/budget-ceilings/"
          query={year ? `&fiscal_year=${year}` : ""}
          readOnly={!can("budget_config", "edit")}
          nameOf={(row) => `${row.ministry_name} ${row.fiscal_year}`}
          columns={[
            { key: "ministry_name", label: t("Ministry") },
            { key: "fiscal_year", label: t("budget.field.fiscalYear") },
            { key: "amount", label: t("Ceiling (USD)"), amount: true },
            { key: "allocated", label: t("Allocated (USD)"), amount: true },
          ]}
          fields={[
            {
              name: "ministry",
              label: t("Ministry"),
              type: "select",
              required: true,
              numericValue: true,
              options: ministries.map((m) => ({ value: m.id, label: m.name })),
            },
            { name: "fiscal_year", label: t("budget.field.fiscalYear"), type: "number", required: true },
            { name: "amount", label: t("Ceiling (USD)"), type: "number", required: true },
          ]}
        />
      )}

      {tab === "allocations" && showForm && (
        <form onSubmit={onCreate} className="card mb-4">
          <div className="card-body">
            <div className="row g-3">
              <div className="col-12 col-md-6">
                <label htmlFor="src-title" className="form-label">{t("budget.field.title")}</label>
                <input id="src-title"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-12 col-md-6">
                <label htmlFor="src-ministry" className="form-label">{t("budget.field.ministry")}</label>
                <select id="src-ministry"
                  value={ministry}
                  onChange={(e) => {
                    setMinistry(e.target.value ? Number(e.target.value) : "");
                    setProposal("");
                  }}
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
                <label htmlFor="src-fiscalyear" className="form-label">{t("budget.field.fiscalYear")}</label>
                <input id="src-fiscalyear"
                  type="number"
                  value={fiscalYear}
                  onChange={(e) => setFiscalYear(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-6 col-md-4">
                <label htmlFor="src-amount" className="form-label">{t("budget.field.amount")}</label>
                <input id="src-amount"
                  type="number"
                  step="any"
                  required
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-12 col-md-5">
                <label htmlFor="src-source" className="form-label">{t("budget.field.source")}</label>
                <select id="src-source"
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
                <label htmlFor="budget-proposal" className="form-label">{t("Approved project proposal")}</label>
                <select
                  id="budget-proposal"
                  className="form-select"
                  value={proposal}
                  onChange={(e) => chooseProposal(e.target.value ? Number(e.target.value) : "")}
                >
                  <option value="">{t("Not linked")}</option>
                  {proposals
                    .filter((p) => p.ministry === ministry)
                    .map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.code}: {p.title}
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

      {tab === "allocations" && <div className="card">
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
            <LoadFailed className="mb-0" onRetry={() => loadAllocations(page)} />
          </div>
        ) : allocations.length === 0 ? (
          <div className="card-body text-secondary small">{year ? t("No budget lines for {year}.", { year }) : t("budget.empty")}</div>
        ) : (
          <>
            <div className="table-responsive">
              <table className="table align-middle mb-0">
                <thead>
                  <tr>
                    <SortTh by="title" sort={sort} onSort={setSort}>{t("budget.field.title")}</SortTh>
                    <SortTh by="ministry__name" sort={sort} onSort={setSort}>{t("budget.field.ministry")}</SortTh>
                    <SortTh by="fiscal_year" sort={sort} onSort={setSort}>{t("budget.field.fiscalYear")}</SortTh>
                    <SortTh by="funding_source__name" sort={sort} onSort={setSort}>{t("budget.field.source")}</SortTh>
                    <SortTh by="amount" sort={sort} onSort={setSort}>{t("budget.field.amount")}</SortTh>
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
                          <div className="d-flex align-items-center gap-2">
                            <div className="progress flex-grow-1" style={{ height: 8, minWidth: 60 }} aria-hidden="true">
                              <div
                                className={`progress-bar ${(a.execution_rate ?? 0) > 100 ? "bg-danger" : ""}`}
                                style={{ width: `${Math.min(a.execution_rate ?? 0, 100)}%` }}
                              />
                              <div
                                className="progress-bar opacity-50"
                                style={{ width: `${(Number(a.committed) / Number(a.amount)) * 100}%` }}
                              />
                            </div>
                            <span className="small text-nowrap">{a.execution_rate ?? 0}%</span>
                          </div>
                          <span className="text-secondary small">
                            {money(a.spent)} / {money(a.amount)}
                          </span>
                          {Number(a.committed) > 0 && (
                            <span className="d-block text-secondary small">
                              {t("Committed: {amount}", { amount: money(a.committed) })}
                            </span>
                          )}
                        </td>
                        <td>
                          <div className="d-flex flex-wrap gap-1">
                            {canCreate && (
                              <button
                                type="button"
                                className="btn btn-sm btn-outline-primary"
                                aria-expanded={openLine?.id === a.id && openLine.view === "expense"}
                                onClick={() => toggleLine(a.id, "expense")}
                              >
                                {t("budget.recordExpense")}
                              </button>
                            )}
                            <button
                              type="button"
                              className="btn btn-sm btn-outline-secondary"
                              aria-expanded={openLine?.id === a.id && openLine.view === "commitments"}
                              onClick={() => toggleLine(a.id, "commitments")}
                            >
                              {t("Commitments")}
                            </button>
                          </div>
                        </td>
                      </tr>
                      {openLine?.id === a.id && openLine.view === "commitments" && (
                        <tr>
                          <td colSpan={7} className="bg-body-tertiary">
                            <Commitments
                              allocation={a.id}
                              commitments={commitments}
                              failed={commitmentsFailed}
                              canCreate={canCreate}
                              canEdit={can("budget_entry", "edit")}
                              canDelete={can("budget_entry", "delete")}
                              onChanged={() => Promise.all([reloadCommitments(), loadAllocations(page)])}
                            />
                          </td>
                        </tr>
                      )}
                      {openLine?.id === a.id && openLine.view === "expense" && (
                        <tr>
                          <td colSpan={7} className="bg-body-tertiary">
                            <form
                              onSubmit={(e) => onRecordExpense(e, a.id)}
                              className="row g-2 align-items-end"
                            >
                              <div className="col-auto">
                                <label htmlFor="src-amount-2" className="form-label small mb-1">
                                  {t("budget.expense.amount")}
                                </label>
                                <input id="src-amount-2"
                                  type="number"
                                  step="any"
                                  required
                                  value={expAmount}
                                  onChange={(e) => setExpAmount(e.target.value)}
                                  className="form-control form-control-sm"
                                />
                              </div>
                              <div className="col-auto">
                                <label htmlFor="src-date" className="form-label small mb-1">
                                  {t("budget.expense.date")}
                                </label>
                                <input id="src-date"
                                  type="date"
                                  value={expDate}
                                  onChange={(e) => setExpDate(e.target.value)}
                                  className="form-control form-control-sm"
                                />
                              </div>
                              {commitments.some((c) => Number(c.open) > 0) && (
                                <div className="col-auto">
                                  <label htmlFor="src-commitment" className="form-label small mb-1">
                                    {t("Paid from commitment")}
                                  </label>
                                  <select
                                    id="src-commitment"
                                    className="form-select form-select-sm"
                                    value={expCommitment}
                                    onChange={(e) => setExpCommitment(e.target.value)}
                                  >
                                    <option value="">{t("c.none")}</option>
                                    {commitments
                                      .filter((c) => Number(c.open) > 0)
                                      .map((c) => (
                                        <option key={c.id} value={c.id}>
                                          {c.reference || c.description} ({money(c.open)})
                                        </option>
                                      ))}
                                  </select>
                                </div>
                              )}
                              <div className="col">
                                <label htmlFor="src-description" className="form-label small mb-1">
                                  {t("budget.expense.description")}
                                </label>
                                <input id="src-description"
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
            
            <div className="card-footer">
              <Pager page={page} pageSize={actualPageSize} total={totalCount} onPage={setPage} />
            </div>
          </>
        )}
      </div>}
    </div>
  );
}
