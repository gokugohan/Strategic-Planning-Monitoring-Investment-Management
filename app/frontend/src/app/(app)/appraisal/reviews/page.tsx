"use client";

import { useEffect, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { ProposalDetail } from "@/components/ProposalDetail";
import { apiFetch, type Paginated } from "@/lib/api";
import { useAsk } from "@/lib/ask";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { stateBadgeClass, type Proposal } from "@/lib/proposals";
import { workflowName } from "@/lib/proposalText";

export default function ReviewerHubPage() {
  const { user } = useAuth();
  const { t, locale } = useI18n();
  const { leave } = useAsk();
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<Proposal | null>(null);
  const [failed, setFailed] = useState(false);
  const [filterState, setFilterState] = useState<string>("pending");

  async function load() {
    setFailed(false);
    try {
      const data = await apiFetch<Paginated<Proposal>>("/api/project-proposals/?page_size=1000");
      setProposals(data.results);
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  const filtered = proposals.filter((p) => {
    if (filterState === "pending") return p.in_review;
    if (filterState === "approved") return p.is_approved;
    if (filterState === "rejected") return p.current_state_code === "rejected";
    return true;
  });

  const counts = {
    pending: proposals.filter((p) => p.in_review).length,
    approved: proposals.filter((p) => p.is_approved).length,
    rejected: proposals.filter((p) => p.current_state_code === "rejected").length,
    all: proposals.length,
  };

  if (!user) return null;

  return (
    <div>
      {/* Header */}
      <div className="d-flex flex-wrap gap-2 align-items-center justify-content-between mb-4">
        <div>
          <h1 className="h3 fw-semibold mb-1">{t("hub.title")}</h1>
          <p className="text-secondary mb-0 small">
            {t("hub.subtitle")}
          </p>
        </div>
      </div>

      {failed && <LoadFailed text={t("proposals.error.load")} onRetry={load} />}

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
                  <div className="fw-bold fs-3 lh-1">{loading || failed ? "–" : counts[s.key]}</div>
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
              {!loading && !failed && <span className="badge bg-secondary">{filtered.length}</span>}
            </div>
            {loading ? (
              <div className="card-body text-secondary small">{t("common.loading")}</div>
            ) : failed ? null : filtered.length === 0 ? (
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
                    onClick={() => selected?.id !== p.id && leave(() => setSelected(p))}
                  >
                    <div className="d-flex justify-content-between align-items-start gap-2">
                      <div className="text-break" style={{ minWidth: 0 }}>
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
                  onClick={() => leave(() => setSelected(null))}
                  aria-label={t("common.close")}
                >
                  <i className="bi bi-x-lg" />
                </button>
              </div>
              <div className="card-body overflow-auto" style={{ maxHeight: 620 }}>
                <h2 className="h5 fw-bold">{selected.title}</h2>
                <ProposalDetail
                  key={selected.id}
                  proposal={selected}
                  onDecided={async () => {
                    await load();
                    setSelected(null);
                  }}
                />
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
