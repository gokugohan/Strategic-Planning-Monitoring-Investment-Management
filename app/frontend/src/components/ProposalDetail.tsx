"use client";

import { useCallback, useEffect, useState } from "react";

import { AppraisalPanel } from "@/components/AppraisalPanel";
import { type Doc, DocumentsCard } from "@/components/goals/DocumentsCard";
import { LoadFailed } from "@/components/LoadFailed";
import { LocationMap } from "@/components/LocationMap";
import { ApiError, apiFetch, type Paginated } from "@/lib/api";
import { formatDate, useI18n } from "@/lib/i18n";
import { usd } from "@/lib/programmes";
import { proposalErrorKey } from "@/lib/proposalErrors";
import { stateBadgeClass, type Proposal } from "@/lib/proposals";
import { workflowName } from "@/lib/proposalText";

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

/** Everything a decision on a proposal needs: what is proposed, its place and
 * documents, the scores, the steps so far, and the steps this person may take. */
export function ProposalDetail({
  proposal,
  onDecided,
}: {
  proposal: Proposal;
  onDecided: () => unknown;
}) {
  const { t, locale } = useI18n();
  const [history, setHistory] = useState<LogEntry[] | null>([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyFailed, setHistoryFailed] = useState(false);
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [docsFailed, setDocsFailed] = useState(false);
  const [comment, setComment] = useState("");
  const [busyTransition, setBusyTransition] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const id = proposal.id;

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    setHistoryFailed(false);
    try {
      setHistory(await apiFetch<LogEntry[]>(`/api/project-proposals/${id}/history/`));
    } catch (e) {
      // Some readers, such as development partners, may not see the steps.
      if (e instanceof ApiError && e.status === 403) setHistory(null);
      else setHistoryFailed(true);
    } finally {
      setHistoryLoading(false);
    }
  }, [id]);

  const loadDocs = useCallback(async () => {
    setDocsFailed(false);
    try {
      const found = await apiFetch<Paginated<Doc>>(
        `/api/documents/?entity_type=proposals.projectproposal&entity_id=${id}&page_size=500`,
      );
      setDocs(found.results);
    } catch {
      setDocsFailed(true);
    }
  }, [id]);

  useEffect(() => {
    loadHistory();
    loadDocs();
  }, [loadHistory, loadDocs]);

  async function decide(transition: string) {
    setBusyTransition(transition);
    setError("");
    try {
      await apiFetch(`/api/project-proposals/${id}/transition/`, {
        method: "POST",
        body: JSON.stringify({ transition, comment }),
      });
      setComment("");
      await onDecided();
      loadHistory();
    } catch (e) {
      setError(t(proposalErrorKey(e, "proposals.error.action")));
    } finally {
      setBusyTransition(null);
    }
  }

  return (
    <div data-unsaved={comment.trim() ? "true" : undefined}>
      <div className="d-flex flex-wrap gap-2 mb-3">
        <span className={`badge ${stateBadgeClass(proposal.current_state_code, proposal.is_approved)}`}>
          {workflowName(
            locale,
            "state",
            proposal.current_state_code,
            proposal.current_state_name ?? t("hub.unknown"),
          )}
        </span>
        <span className="badge bg-white text-dark border text-wrap text-start">
          <i className="bi bi-building me-1" aria-hidden />{proposal.ministry_name}
        </span>
        {proposal.municipality_name && (
          <span className="badge bg-white text-dark border">
            <i className="bi bi-geo-alt me-1" aria-hidden />{proposal.municipality_name}
          </span>
        )}
        {proposal.estimated_cost && (
          <span className="badge bg-white text-dark border">
            <i className="bi bi-cash me-1" aria-hidden />{usd(proposal.estimated_cost)}
          </span>
        )}
        {proposal.priority_score !== null && (
          <span className="badge bg-white text-dark border">
            {t("Priority {n} of 100", { n: proposal.priority_score })}
          </span>
        )}
      </div>

      <div className="mb-4 p-3 bg-light rounded">
        <p className="mb-0 small" style={{ whiteSpace: "pre-wrap" }}>
          {proposal.description || t("No description was given.")}
        </p>
      </div>
      {proposal.feasibility_notes && (
        <div className="mb-4">
          <h3 className="h6">{t("Feasibility")}</h3>
          <p className="small mb-0" style={{ whiteSpace: "pre-wrap" }}>{proposal.feasibility_notes}</p>
        </div>
      )}

      {proposal.latitude !== null && proposal.longitude !== null && (
        <div className="mb-4">
          <LocationMap latitude={proposal.latitude} longitude={proposal.longitude} height={220} />
        </div>
      )}

      {docsFailed ? (
        <LoadFailed text={t("The documents could not be loaded.")} onRetry={loadDocs} />
      ) : (
        docs && (
          <DocumentsCard
            entityType="proposals.projectproposal"
            entityId={id}
            ministry={proposal.ministry}
            docs={docs}
            canUpload={proposal.can_edit}
            onChanged={async () => {
              await loadDocs();
              setNotice(t("Document attached."));
            }}
          />
        )
      )}
      {notice && <div className="alert alert-success py-2 small" role="status">{notice}</div>}

      {proposal.needs_other_reviewer && (
        <div className="alert alert-info small py-2">
          <i className="bi bi-people me-1" aria-hidden /> {t("proposals.otherReviewer")}
        </div>
      )}

      <AppraisalPanel proposal={id} />

      {/* Action Panel */}
      {proposal.available_transitions.length > 0 && (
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
            {proposal.available_transitions.some((tr) => tr.comment_required) && (
              <div id="review-comment-help" className="form-text">
                {t("hub.commentHelp", {
                  actions: proposal.available_transitions
                    .filter((tr) => tr.comment_required)
                    .map((tr) => workflowName(locale, "step", tr.code, tr.name))
                    .join(", "),
                })}
              </div>
            )}
          </div>
          {error && <div className="alert alert-danger py-2 small" role="alert">{error}</div>}
          <div className="d-flex flex-wrap gap-2">
            {proposal.available_transitions.map((tr) => {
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
                  onClick={() => decide(tr.code)}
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

      {history !== null && (
      <div>
        <h3 className="h6 fw-semibold text-uppercase text-secondary mb-3">
          <i className="bi bi-clock-history me-1" /> {t("hub.history")}
        </h3>
        {historyFailed ? (
          <LoadFailed onRetry={loadHistory} />
        ) : historyLoading ? (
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
      )}
    </div>
  );
}
