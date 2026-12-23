"use client";

import { useEffect, useState } from "react";

import { AppraisalPanel } from "@/components/AppraisalPanel";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, useI18n } from "@/lib/i18n";
import { proposalErrorKey } from "@/lib/proposalErrors";
import { workflowName } from "@/lib/proposalText";

interface Transition {
  code: string;
  name: string;
  comment_required: boolean;
}

interface LogEntry {
  id: number;
  from_state_code: string | null;
  from_state_name: string | null;
  to_state_code: string | null;
  to_state_name: string | null;
  actor_email: string | null;
  comment: string;
  created_at: string;
}

interface Proposal {
  id: number;
  code: string;
  title: string;
  description: string;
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

const REVIEW_STATES = ["submitted", "technical_review", "financial_review"];

export default function ReviewerHubPage() {
  const { user } = useAuth();
  const { t, locale } = useI18n();
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<Proposal | null>(null);
  const [history, setHistory] = useState<LogEntry[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [comment, setComment] = useState("");
  const [busyTransition, setBusyTransition] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [filterState, setFilterState] = useState<string>("pending");

  async function load() {
    try {
      // Fetch all proposals (scoped to user's RBAC)
      const data = await apiFetch<Proposal[]>("/api/project-proposals/?page_size=200");
      // Handle both paginated and plain array
      const items = Array.isArray(data) ? data : (data as any).results ?? [];
      setProposals(items);
    } catch {
      setError(t("proposals.error.load"));
    } finally {
      setLoading(false);
    }
  }

  async function loadHistory(id: number) {
    setHistoryLoading(true);
    try {
      const logs = await apiFetch<LogEntry[]>(`/api/project-proposals/${id}/history/`);
      setHistory(Array.isArray(logs) ? logs : []);
    } catch {
      setHistory([]);
    } finally {
      setHistoryLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function doTransition(proposal: Proposal, transitionCode: string) {
    setBusyTransition(transitionCode);
    setError("");
    try {
      await apiFetch(`/api/project-proposals/${proposal.id}/transition/`, {
        method: "POST",
        body: JSON.stringify({ transition: transitionCode, comment }),
      });
      setComment("");
      await load();
      // Refresh the selected item with fresh data
      setSelected(null);
    } catch (e) {
      setError(t(proposalErrorKey(e, "proposals.error.action")));
    } finally {
      setBusyTransition(null);
    }
  }

  const filtered = proposals.filter((p) => {
    if (filterState === "pending") return REVIEW_STATES.includes(p.current_state_code ?? "");
    if (filterState === "approved") return p.is_approved;
    if (filterState === "rejected") return p.current_state_code === "rejected";
    return true;
  });

  const counts = {
    pending: proposals.filter((p) => REVIEW_STATES.includes(p.current_state_code ?? "")).length,
    approved: proposals.filter((p) => p.is_approved).length,
    rejected: proposals.filter((p) => p.current_state_code === "rejected").length,
    all: proposals.length,
  };

  if (!user) return null;

  return (
    <div>
      {/* Header */}
      <div className="d-flex align-items-center justify-content-between mb-4">
        <div>
          <h1 className="h3 fw-semibold mb-1">{t("hub.title")}</h1>
          <p className="text-secondary mb-0 small">
            {t("hub.subtitle")}
          </p>
        </div>
      </div>

      {error && <div className="alert alert-danger py-2 small">{error}</div>}

      {/* Summary Stats */}
      <div className="row g-3 mb-4">
        {(
          [
            { key: "pending", label: t("hub.pending"), icon: "bi-hourglass-split", color: "text-warning" },
            { key: "approved", label: t("hub.approved"), icon: "bi-check-circle", color: "text-success" },
            { key: "rejected", label: t("hub.rejected"), icon: "bi-x-circle", color: "text-danger" },
            { key: "all", label: t("hub.all"), icon: "bi-folder2-open", color: "text-primary" },
          ] as const
        ).map((s) => (
          <div key={s.key} className="col-6 col-xl-3">
            <button
              className={`card w-100 border-0 text-start shadow-sm ${filterState === s.key ? "border-primary border-2" : ""}`}
              style={{ cursor: "pointer", outline: filterState === s.key ? "2px solid var(--tl-red)" : "none" }}
              onClick={() => setFilterState(s.key)}
            >
              <div className="card-body d-flex align-items-center gap-3">
                <div
                  className="rounded-circle d-flex align-items-center justify-content-center"
                  style={{ width: 48, height: 48, background: "rgba(0,0,0,0.04)" }}
                >
                  <i className={`bi ${s.icon} fs-4 ${s.color}`} />
                </div>
                <div>
                  <div className="fw-bold fs-3 lh-1">{counts[s.key]}</div>
                  <div className="text-secondary small">{t(s.label)}</div>
                </div>
              </div>
            </button>
          </div>
        ))}
      </div>

      {/* Two-panel layout: list + detail */}
      <div className="row g-4">
        {/* Proposal List */}
        <div className={`col-12 ${selected ? "col-xl-5" : "col-xl-12"}`}>
          <div className="card h-100">
            <div className="card-header d-flex justify-content-between align-items-center">
              <span className="fw-semibold">
                {t(`hub.list.${filterState}`)}
              </span>
              <span className="badge bg-secondary">{filtered.length}</span>
            </div>
            {loading ? (
              <div className="card-body text-secondary small">{t("common.loading")}</div>
            ) : filtered.length === 0 ? (
              <div className="card-body text-secondary small">
                <i className="bi bi-inbox me-2" />
                {t("hub.empty")}
              </div>
            ) : (
              <div className="list-group list-group-flush overflow-auto" style={{ maxHeight: 620 }}>
                {filtered.map((p) => (
                  <button
                    key={p.id}
                    className={`list-group-item list-group-item-action text-start p-3 ${selected?.id === p.id ? "active" : ""}`}
                    onClick={() => {
                      setSelected(p);
                      setComment("");
                      loadHistory(p.id);
                    }}
                  >
                    <div className="d-flex justify-content-between align-items-start gap-2">
                      <div className="text-truncate">
                        <div className={`fw-semibold small mb-1 ${selected?.id === p.id ? "text-white" : ""}`}>{p.code}</div>
                        <div className={`fw-medium ${selected?.id === p.id ? "text-white" : ""}`}>{p.title}</div>
                        <div className={`small mt-1 ${selected?.id === p.id ? "text-white-50" : "text-secondary"}`}>
                          <i className="bi bi-building me-1" />{p.ministry_name}
                        </div>
                      </div>
                      <div className="flex-shrink-0 text-end">
                        <span className={`badge ${stateBadgeClass(p.current_state_code, p.is_approved)}`}>
                          {workflowName(locale, "state", p.current_state_code, p.current_state_name)}
                        </span>
                        {p.available_transitions.length > 0 && (
                          <div className="mt-1">
                            <span className="badge bg-warning text-dark" style={{ fontSize: "0.7rem" }}>
                              {t("hub.actionRequired")}
                            </span>
                          </div>
                        )}
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Detail Panel */}
        {selected && (
          <div className="col-12 col-xl-7">
            <div className="card h-100">
              <div className="card-header d-flex justify-content-between align-items-center">
                <span className="fw-semibold">{selected.code} — {t("hub.panel")}</span>
                <button
                  className="btn btn-sm btn-outline-secondary"
                  onClick={() => setSelected(null)}
                  aria-label={t("common.close")}
                >
                  <i className="bi bi-x-lg" />
                </button>
              </div>
              <div className="card-body overflow-auto" style={{ maxHeight: 620 }}>
                {/* Proposal Info */}
                <h2 className="h5 fw-bold">{selected.title}</h2>
                <div className="d-flex flex-wrap gap-2 mb-3">
                  <span className={`badge ${stateBadgeClass(selected.current_state_code, selected.is_approved)}`}>
                    {workflowName(
                      locale,
                      "state",
                      selected.current_state_code,
                      selected.current_state_name ?? t("hub.unknown"),
                    )}
                  </span>
                  <span className="badge bg-white text-dark border">
                    <i className="bi bi-building me-1" />{selected.ministry_name}
                  </span>
                  {selected.municipality_name && (
                    <span className="badge bg-white text-dark border">
                      <i className="bi bi-geo-alt me-1" />{selected.municipality_name}
                    </span>
                  )}
                  {selected.estimated_cost && (
                    <span className="badge bg-white text-dark border">
                      <i className="bi bi-cash me-1" />${Number(selected.estimated_cost).toLocaleString("en-US")}
                    </span>
                  )}
                </div>

                {selected.description && (
                  <div className="mb-4 p-3 bg-light rounded">
                    <p className="mb-0 small">{selected.description}</p>
                  </div>
                )}

                {selected.needs_other_reviewer && (
                  <div className="alert alert-info small py-2">
                    <i className="bi bi-people me-1" /> {t("proposals.otherReviewer")}
                  </div>
                )}

                <AppraisalPanel proposal={selected.id} />

                {/* Action Panel */}
                {selected.available_transitions.length > 0 && (
                  <div className="mb-4">
                    <h3 className="h6 fw-semibold text-uppercase text-secondary mb-2">
                      <i className="bi bi-play-circle me-1" /> {t("hub.actions")}
                    </h3>
                    <div className="mb-3">
                      <label className="form-label small fw-medium" htmlFor="review-comment">
                        {t("hub.comment")}
                      </label>
                      <textarea
                        id="review-comment"
                        aria-describedby="review-comment-help"
                        value={comment}
                        onChange={(e) => setComment(e.target.value)}
                        className="form-control form-control-sm"
                        rows={2}
                        placeholder={t("hub.commentPlaceholder")}
                      />
                      {selected.available_transitions.some((tr) => tr.comment_required) && (
                        <div id="review-comment-help" className="form-text">
                          {t("hub.commentHelp", {
                            actions: selected.available_transitions
                              .filter((tr) => tr.comment_required)
                              .map((tr) => workflowName(locale, "step", tr.code, tr.name))
                              .join(", "),
                          })}
                        </div>
                      )}
                    </div>
                    <div className="d-flex flex-wrap gap-2">
                      {selected.available_transitions.map((tr) => {
                        const isApproval = tr.code.includes("approve") || tr.code.includes("fund");
                        const isRejection = tr.code.includes("reject");
                        const btnClass = isApproval
                          ? "btn-success"
                          : isRejection
                          ? "btn-danger"
                          : "btn-primary";
                        return (
                          <button
                            key={tr.code}
                            className={`btn ${btnClass}`}
                            disabled={
                              busyTransition !== null || (tr.comment_required && !comment.trim())
                            }
                            onClick={() => doTransition(selected, tr.code)}
                          >
                            {busyTransition === tr.code ? (
                              <><span className="spinner-border spinner-border-sm me-1" />{t("hub.processing")}</>
                            ) : (
                              <>{isApproval && <i className="bi bi-check-circle me-1" />}
                                {isRejection && <i className="bi bi-x-circle me-1" />}
                                {!isApproval && !isRejection && <i className="bi bi-arrow-right-circle me-1" />}
                                {workflowName(locale, "step", tr.code, tr.name)}</>
                            )}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* Workflow History */}
                <div>
                  <h3 className="h6 fw-semibold text-uppercase text-secondary mb-3">
                    <i className="bi bi-clock-history me-1" /> {t("hub.history")}
                  </h3>
                  {historyLoading ? (
                    <div className="text-secondary small">{t("common.loading")}</div>
                  ) : history.length === 0 ? (
                    <div className="text-secondary small fst-italic">{t("hub.noHistory")}</div>
                  ) : (
                    <div className="d-flex flex-column gap-2">
                      {history.map((log) => (
                        <div key={log.id} className="d-flex gap-3 small">
                          <div
                            className="rounded-circle bg-primary d-flex align-items-center justify-content-center flex-shrink-0 mt-1"
                            style={{ width: 28, height: 28 }}
                          >
                            <i className="bi bi-arrow-right text-white" style={{ fontSize: "0.7rem" }} />
                          </div>
                          <div className="flex-1">
                            <div className="fw-medium">
                              {workflowName(locale, "state", log.from_state_code, log.from_state_name)} →{" "}
                              <span className="text-primary">
                                {workflowName(locale, "state", log.to_state_code, log.to_state_name)}
                              </span>
                            </div>
                            <div className="text-secondary">
                              {t("hub.by", { who: log.actor_email ?? "—" })} · {formatDate(log.created_at)}
                            </div>
                            {log.comment && (
                              <div className="mt-1 p-2 bg-light rounded fst-italic">&ldquo;{log.comment}&rdquo;</div>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
