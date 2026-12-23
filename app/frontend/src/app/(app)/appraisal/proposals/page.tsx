"use client";

import { useEffect, useRef, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, useI18n } from "@/lib/i18n";
import { useCan } from "@/lib/permissions";
import { proposalErrorKey } from "@/lib/proposalErrors";
import { workflowName } from "@/lib/proposalText";
import { useYear, withYear } from "@/lib/year";
import { DataTableHeader } from "@/components/DataTableHeader";
import { YearSelect } from "@/components/YearSelect";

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
  comment_required: boolean;
}

interface Proposal {
  id: number;
  code: string;
  title: string;
  description: string;
  ministry: number;
  ministry_name: string;
  municipality: number | null;
  municipality_name: string | null;
  estimated_cost: string | null;
  priority_score: number | null;
  current_state_code: string | null;
  current_state_name: string | null;
  is_approved: boolean;
  available_transitions: Transition[];
  needs_other_reviewer: boolean;
  can_edit: boolean;
}

interface LogEntry {
  id: number;
  actor_email: string | null;
  comment: string;
  created_at: string;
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
  const { user } = useAuth();
  const canCreate = can("proposal", "create");
  // Opening the form preselects the user's own ministry (the only choice for
  // ministry-scoped roles).
  const toggleForm = () => {
    if (showForm) {
      closeForm();
      return;
    }
    setNotice("");
    setShowForm(true);
    if (user?.region) setMunicipality(user.region);
    if (ministry === "" && ownMinistry !== null) setMinistry(ownMinistry);
  };
  const { t, locale } = useI18n();
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [ministries, setMinistries] = useState<Ministry[]>([]);
  const [municipalities, setMunicipalities] = useState<Municipality[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);
  // The proposal being edited; null while creating a new one.
  const [editing, setEditing] = useState<Proposal | null>(null);
  const [revision, setRevision] = useState<LogEntry | null>(null);
  const formRef = useRef<HTMLFormElement>(null);
  // A decision waiting for its reason (revision request, rejection).
  const [asking, setAsking] = useState<{ proposal: Proposal; step: Transition } | null>(null);
  const [reason, setReason] = useState("");
  const dialogRef = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (asking) dialogRef.current?.showModal();
  }, [asking]);

  // Pagination & Filter state
  const [year, setYear] = useYear();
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
  }, [debouncedSearch, filterMinistry, pageSize, year]);

  const request = useRef(0); // a slow answer for an earlier choice is dropped

  async function loadProposals(p = page) {
    const mine = ++request.current;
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
      url = withYear(url, year);
      const data = await apiFetch<Paginated<Proposal>>(url);
      if (mine !== request.current) return;
      setProposals(data.results);
      setTotalCount(data.count);
    } catch (e) {
      if (mine === request.current) setError(t(proposalErrorKey(e, "proposals.error.load")));
    } finally {
      if (mine === request.current) setLoading(false);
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
    ]).catch(() => setError(t("proposals.error.reference")));
  }, []);

  // Fetch Proposals when page or filters change
  useEffect(() => {
    loadProposals(page);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, debouncedSearch, filterMinistry, pageSize, year]);

  function closeForm() {
    setShowForm(false);
    setEditing(null);
    setRevision(null);
    setCode("");
    setTitle("");
    setMinistry("");
    setMunicipality("");
    setCost("");
    setPriority("");
    setDescription("");
  }

  async function openEdit(id: number) {
    setError("");
    setNotice("");
    setBusyId(id);
    try {
      // Read it again: the list may be older than the last change.
      const p = await apiFetch<Proposal>(`/api/project-proposals/${id}/`);
      const logs =
        p.current_state_code === "revision_requested"
          ? await apiFetch<LogEntry[]>(`/api/project-proposals/${id}/history/`)
          : [];
      setCode(p.code);
      setTitle(p.title);
      setMinistry(p.ministry);
      setMunicipality(p.municipality ?? "");
      setCost(p.estimated_cost ?? "");
      setPriority(p.priority_score?.toString() ?? "");
      setDescription(p.description);
      setRevision(logs[0] ?? null); // newest first
      setEditing(p);
      setShowForm(true);
    } catch (e) {
      setError(t(proposalErrorKey(e, "proposals.error.open")));
    } finally {
      setBusyId(null);
    }
  }

  // The form is above the list: bring it into view when a row's Edit is used.
  useEffect(() => {
    if (!editing) return;
    formRef.current?.scrollIntoView({ block: "center" });
    formRef.current?.querySelector<HTMLInputElement>("#proposal-title")?.focus({ preventScroll: true });
  }, [editing]);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (ministry === "") {
      setError(t("proposals.error.chooseMinistry"));
      return;
    }
    setSaving(true);
    try {
      await apiFetch(`/api/project-proposals/${editing ? `${editing.id}/` : ""}`, {
        method: editing ? "PATCH" : "POST",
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
      closeForm();
      if (editing) {
        setNotice(t("proposals.saved"));
        await loadProposals(page);
        return;
      }
      // Newest first, so the new proposal is on page 1.
      if (page === 1) await loadProposals(1);
      else setPage(1);
    } catch (e) {
      setError(t(proposalErrorKey(e, "proposals.error.save")));
    } finally {
      setSaving(false);
    }
  }

  async function runTransition(id: number, transition: string, comment = "") {
    setBusyId(id);
    setError("");
    setNotice("");
    try {
      await apiFetch(`/api/project-proposals/${id}/transition/`, {
        method: "POST",
        body: JSON.stringify({ transition, comment }),
      });
      if (editing?.id === id) closeForm(); // it may be locked now
      await loadProposals(page);
    } catch (e) {
      setError(t(proposalErrorKey(e, "proposals.error.action")));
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
      <div className="d-flex align-items-center justify-content-between mb-3">
        <h1 className="h3 fw-semibold mb-0">{t("proposals.title")}</h1>
        {canCreate && (
          <button onClick={toggleForm} className="btn btn-primary">
            {showForm ? t("common.cancel") : t("proposals.new")}
          </button>
        )}
      </div>

      <YearSelect
        year={year}
        onChange={(next) => {
          setPage(1);
          setYear(next);
        }}
        note={t("A year shows the proposals first submitted in it; drafts appear in the year they were created. The status is today's.")}
      />

      {error && <div className="alert alert-danger py-2 small">{error}</div>}
      {notice && (
        <div className="alert alert-success py-2 small" role="status">
          {notice}
        </div>
      )}

      {showForm && (
        <form ref={formRef} onSubmit={onSubmit} className="card mb-4">
          <div className="card-body">
            {editing && (
              <h2 className="h6 fw-semibold mb-3">
                {t("proposals.editTitle")}: {editing.code}
              </h2>
            )}
            {editing?.current_state_code === "revision_requested" && (
              <div className="alert alert-warning py-2 small">
                <div className="fw-semibold">
                  {t("proposals.reviewerComment")}
                  {revision && (
                    <span className="fw-normal">
                      {" "}
                      · {revision.actor_email ? `${revision.actor_email} · ` : ""}
                      {formatDate(revision.created_at)}
                    </span>
                  )}
                </div>
                <div style={{ whiteSpace: "pre-wrap" }}>
                  {revision?.comment || t("proposals.noComment")}
                </div>
              </div>
            )}
            <div className="row g-3">
              <div className="col-12 col-md-3">
                <label className="form-label" htmlFor="proposal-code">{t("proposals.field.code")}</label>
                <input
                  id="proposal-code"
                  required
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  className="form-control"
                  placeholder="PROP-XXX"
                />
              </div>
              <div className="col-12 col-md-9">
                <label className="form-label" htmlFor="proposal-title">{t("proposals.field.title")}</label>
                <input
                  id="proposal-title"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="form-control"
                />
              </div>

              <div className="col-12 col-md-6">
                <label className="form-label" htmlFor="proposal-ministry">{t("proposals.field.ministry")}</label>
                <select
                  id="proposal-ministry"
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
                <label className="form-label" htmlFor="proposal-municipality">{t("proposals.field.municipality")}</label>
                <select
                  id="proposal-municipality"
                  value={municipality}
                  disabled={Boolean(user?.region)}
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
                <label className="form-label" htmlFor="proposal-cost">{t("proposals.field.cost")}</label>
                <input
                  id="proposal-cost"
                  type="number"
                  step="any"
                  value={cost}
                  onChange={(e) => setCost(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-6 col-md-4">
                <label className="form-label" htmlFor="proposal-priority">{t("proposals.field.priority")}</label>
                <input
                  id="proposal-priority"
                  type="number"
                  min="0"
                  max="100"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                  className="form-control"
                />
              </div>

              <div className="col-12">
                <label className="form-label" htmlFor="proposal-description">{t("proposals.field.description")}</label>
                <textarea
                  id="proposal-description"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="form-control"
                  rows={editing ? 6 : 2}
                />
              </div>

              <div className="col-12">
                <button type="submit" disabled={saving} className="btn btn-primary">
                  {saving
                    ? t("common.loading")
                    : editing
                      ? t("common.save")
                      : t("proposals.create")}
                </button>
                {editing && (
                  <button
                    type="button"
                    onClick={closeForm}
                    disabled={saving}
                    className="btn btn-outline-secondary ms-2"
                  >
                    {t("common.cancel")}
                  </button>
                )}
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
              <span className="me-2 text-secondary small text-nowrap">{t("proposals.field.ministry")}:</span>
              <select aria-label={t("Ministry")}
                className="form-select form-select-sm"
                value={filterMinistry}
                onChange={(e) => setFilterMinistry(e.target.value ? Number(e.target.value) : "")}
              >
                <option value="">{t("proposals.allMinistries")}</option>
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
          <div className="card-body text-secondary small">{year ? t("No proposals for {year}.", { year }) : t("proposals.empty")}</div>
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
                          ? Number(p.estimated_cost).toLocaleString("en-US")
                          : "—"}
                      </td>
                      <td>
                        <span
                          className={`badge ${stateBadgeClass(p.current_state_code, p.is_approved)}`}
                        >
                          {workflowName(locale, "state", p.current_state_code, p.current_state_name)}
                        </span>
                        {year && p.current_state_code === "draft" && (
                          <span className="d-block small text-secondary">{t("Draft created in {year}", { year })}</span>
                        )}
                      </td>
                      <td>
                        <div className="d-flex flex-wrap gap-1">
                          {p.can_edit && (
                            <button
                              disabled={busyId === p.id}
                              onClick={() => openEdit(p.id)}
                              className="btn btn-sm btn-outline-secondary"
                              aria-label={`${t("proposals.edit")} ${p.code}`}
                            >
                              <i className="bi bi-pencil me-1" />
                              {t("proposals.edit")}
                            </button>
                          )}
                          {p.needs_other_reviewer && (
                            <span className="text-secondary small">
                              {t("proposals.otherReviewer")}
                            </span>
                          )}
                          {p.available_transitions.length === 0 &&
                          !p.needs_other_reviewer &&
                          !p.can_edit ? (
                            <span className="text-secondary small">—</span>
                          ) : (
                            p.available_transitions.map((tr) => (
                              <button
                                key={tr.code}
                                disabled={busyId === p.id}
                                onClick={() => {
                                  if (tr.comment_required) {
                                    setReason("");
                                    setAsking({ proposal: p, step: tr });
                                  } else {
                                    runTransition(p.id, tr.code);
                                  }
                                }}
                                className="btn btn-sm btn-outline-primary"
                              >
                                {workflowName(locale, "step", tr.code, tr.name)}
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
                {t("table.range", {
                  from: totalCount === 0 ? 0 : (page - 1) * actualPageSize + 1,
                  to: Math.min(page * actualPageSize, totalCount),
                  total: totalCount,
                })}
              </small>

              {totalPages > 1 && (
                <nav aria-label={t("table.pages")}>
                  <ul className="pagination pagination-sm mb-0">
                    <li className={`page-item ${page === 1 ? "disabled" : ""}`}>
                      <button
                        className="page-link"
                        onClick={() => setPage((p) => p - 1)}
                        disabled={page === 1}
                        aria-label={t("common.previous")}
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
                        aria-label={t("common.next")}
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

      {asking && (
        <dialog
          ref={dialogRef}
          onClose={() => setAsking(null)}
          aria-labelledby="reason-heading"
          className="app-dialog shadow"
        >
          <form
            className="p-4"
            onSubmit={(e) => {
              e.preventDefault();
              if (!reason.trim()) return;
              const { proposal, step } = asking;
              setAsking(null);
              runTransition(proposal.id, step.code, reason.trim());
            }}
          >
            <h2 id="reason-heading" className="h5 fw-semibold mb-1">
              {workflowName(locale, "step", asking.step.code, asking.step.name)}
            </h2>
            <p className="text-secondary small">
              {asking.proposal.code} — {asking.proposal.title}
            </p>
            <label className="form-label" htmlFor="reason-text">
              {t("proposals.reason")}
            </label>
            <textarea
              id="reason-text"
              className="form-control"
              rows={4}
              required
              autoFocus
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              aria-describedby="reason-help"
            />
            <div id="reason-help" className="form-text mb-3">
              {t("proposals.reasonHelp")}
            </div>
            <div className="d-flex flex-wrap gap-2">
              <button type="submit" disabled={!reason.trim()} className="btn btn-primary">
                {workflowName(locale, "step", asking.step.code, asking.step.name)}
              </button>
              <button
                type="button"
                onClick={() => dialogRef.current?.close()}
                className="btn btn-outline-secondary"
              >
                {t("common.cancel")}
              </button>
            </div>
          </form>
        </dialog>
      )}
    </div>
  );
}
