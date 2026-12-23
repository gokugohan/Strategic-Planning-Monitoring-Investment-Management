"use client";

import { useEffect, useState } from "react";

import { ApiError, apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useCan } from "@/lib/permissions";
import { DataTableHeader } from "@/components/DataTableHeader";

interface Ministry {
  id: number;
  name: string;
}

interface Municipality {
  id: number;
  name: string;
}

interface Transition {
  code: string;
  name: string;
  target_state: string;
}

interface Proposal {
  id: number;
  code: string;
  title: string;
  ministry_name: string;
  municipality_name: string | null;
  estimated_cost: string | null;
  priority_score: number | null;
  current_state_code: string | null;
  current_state_name: string | null;
  is_approved: boolean;
  available_transitions: Transition[];
  needs_other_reviewer: boolean;
}

function stateBadgeClass(code: string | null, approved: boolean): string {
  if (approved) return "bg-success";
  if (code === "rejected") return "bg-danger";
  if (code === "revision_requested") return "bg-warning text-dark";
  if (code === "draft") return "bg-secondary";
  return "bg-info text-dark";
}

export default function ProposalsPage() {
  const { can, ministryChoices, ownMinistry } = useCan();
  const canCreate = can("proposal", "create");
  // Opening the form preselects the user's own ministry (the only choice for
  // ministry-scoped roles).
  const toggleForm = () => {
    setShowForm((s) => !s);
    if (ministry === "" && ownMinistry !== null) setMinistry(ownMinistry);
  };
  const { t } = useI18n();
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [ministries, setMinistries] = useState<Ministry[]>([]);
  const [municipalities, setMunicipalities] = useState<Municipality[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);

  // Pagination & Filter state
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number | "all">(10);
  const [totalCount, setTotalCount] = useState(0);

  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [filterMinistry, setFilterMinistry] = useState<number | "">("");

  // Form State
  const [code, setCode] = useState("");
  const [title, setTitle] = useState("");
  const [ministry, setMinistry] = useState<number | "">("");
  const [municipality, setMunicipality] = useState<number | "">("");
  const [cost, setCost] = useState("");
  const [priority, setPriority] = useState("");
  const [description, setDescription] = useState("");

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

  async function loadProposals(p = page) {
    setLoading(true);
    try {
      const ps = pageSize === "all" ? 1000 : pageSize;
      let url = `/api/project-proposals/?page=${p}&page_size=${ps}`;
      if (debouncedSearch) {
        url += `&search=${encodeURIComponent(debouncedSearch)}`;
      }
      if (filterMinistry !== "") {
        url += `&ministry=${filterMinistry}`;
      }
      const data = await apiFetch<Paginated<Proposal>>(url);
      setProposals(data.results);
      setTotalCount(data.count);
    } finally {
      setLoading(false);
    }
  }

  // Initial load
  useEffect(() => {
    Promise.all([
      apiFetch<Paginated<Ministry>>("/api/ministries/?page_size=100").then((d) =>
        setMinistries(d.results),
      ),
      apiFetch<Paginated<Municipality>>("/api/municipalities/?page_size=100").then((d) =>
        setMunicipalities(d.results),
      ),
    ]).catch(() => setError("Failed to load reference data."));
  }, []);

  // Fetch Proposals when page or filters change
  useEffect(() => {
    loadProposals(page);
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
      await apiFetch("/api/project-proposals/", {
        method: "POST",
        body: JSON.stringify({
          code,
          title,
          ministry,
          municipality: municipality === "" ? null : municipality,
          estimated_cost: cost || null,
          priority_score: priority ? Number(priority) : null,
          description,
        }),
      });
      setCode("");
      setTitle("");
      setMinistry("");
      setMunicipality("");
      setCost("");
      setPriority("");
      setDescription("");
      setShowForm(false);
      const newLastPage = Math.ceil((totalCount + 1) / actualPageSize);
      setPage(newLastPage);
    } catch {
      setError("Failed to create proposal (check the code is unique).");
    } finally {
      setSaving(false);
    }
  }

  async function runTransition(id: number, transition: string) {
    setBusyId(id);
    setError("");
    try {
      await apiFetch(`/api/project-proposals/${id}/transition/`, {
        method: "POST",
        body: JSON.stringify({ transition }),
      });
      await loadProposals(page);
    } catch (e) {
      const detail = e instanceof ApiError ? (e.data as { detail?: string } | null)?.detail : "";
      setError(detail || "Transition failed — you may not have permission for this action.");
    } finally {
      setBusyId(null);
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
        <h1 className="h3 fw-semibold mb-0">{t("proposals.title")}</h1>
        {canCreate && (
          <button onClick={toggleForm} className="btn btn-primary">
            {showForm ? t("common.cancel") : t("proposals.new")}
          </button>
        )}
      </div>

      {error && <div className="alert alert-danger py-2 small">{error}</div>}

      {showForm && (
        <form onSubmit={onCreate} className="card mb-4">
          <div className="card-body">
            <div className="row g-3">
              <div className="col-12 col-md-3">
                <label className="form-label">{t("proposals.field.code")}</label>
                <input
                  required
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  className="form-control"
                  placeholder="PROP-XXX"
                />
              </div>
              <div className="col-12 col-md-9">
                <label className="form-label">{t("proposals.field.title")}</label>
                <input
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="form-control"
                />
              </div>

              <div className="col-12 col-md-6">
                <label className="form-label">{t("proposals.field.ministry")}</label>
                <select
                  value={ministry}
                  onChange={(e) => setMinistry(e.target.value ? Number(e.target.value) : "")}
                  className="form-select"
                  required
                >
                  <option value="">—</option>
                  {ministryChoices("proposal", ministries).map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-12 col-md-6">
                <label className="form-label">{t("proposals.field.municipality")}</label>
                <select
                  value={municipality}
                  onChange={(e) =>
                    setMunicipality(e.target.value ? Number(e.target.value) : "")
                  }
                  className="form-select"
                >
                  <option value="">—</option>
                  {municipalities.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="col-6 col-md-4">
                <label className="form-label">{t("proposals.field.cost")}</label>
                <input
                  type="number"
                  step="any"
                  value={cost}
                  onChange={(e) => setCost(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-6 col-md-4">
                <label className="form-label">{t("proposals.field.priority")}</label>
                <input
                  type="number"
                  min="0"
                  max="100"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                  className="form-control"
                />
              </div>

              <div className="col-12">
                <label className="form-label">{t("proposals.field.description")}</label>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="form-control"
                  rows={2}
                />
              </div>

              <div className="col-12">
                <button type="submit" disabled={saving} className="btn btn-primary">
                  {saving ? t("common.loading") : t("proposals.create")}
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
        ) : proposals.length === 0 ? (
          <div className="card-body text-secondary small">{t("proposals.empty")}</div>
        ) : (
          <>
            <div className="table-responsive">
              <table className="table align-middle mb-0">
                <thead>
                  <tr>
                    <th>{t("proposals.field.code")}</th>
                    <th>{t("proposals.field.title")}</th>
                    <th>{t("proposals.field.ministry")}</th>
                    <th>{t("proposals.field.cost")}</th>
                    <th>{t("proposals.field.status")}</th>
                    <th>{t("proposals.field.actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {proposals.map((p) => (
                    <tr key={p.id}>
                      <td className="text-nowrap fw-medium">{p.code}</td>
                      <td>{p.title}</td>
                      <td className="text-secondary">{p.ministry_name}</td>
                      <td className="text-secondary">
                        {p.estimated_cost
                          ? Number(p.estimated_cost).toLocaleString()
                          : "—"}
                      </td>
                      <td>
                        <span
                          className={`badge ${stateBadgeClass(p.current_state_code, p.is_approved)}`}
                        >
                          {p.current_state_name ?? "—"}
                        </span>
                      </td>
                      <td>
                        <div className="d-flex flex-wrap gap-1">
                          {p.needs_other_reviewer && (
                            <span className="text-secondary small">
                              {t("proposals.otherReviewer")}
                            </span>
                          )}
                          {p.available_transitions.length === 0 && !p.needs_other_reviewer ? (
                            <span className="text-secondary small">—</span>
                          ) : (
                            p.available_transitions.map((tr) => (
                              <button
                                key={tr.code}
                                disabled={busyId === p.id}
                                onClick={() => runTransition(p.id, tr.code)}
                                className="btn btn-sm btn-outline-primary"
                              >
                                {tr.name}
                              </button>
                            ))
                          )}
                        </div>
                      </td>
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
                <nav aria-label="Project Proposals pagination">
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
