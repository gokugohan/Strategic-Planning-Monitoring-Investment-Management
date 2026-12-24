"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { ProposalDetail } from "@/components/ProposalDetail";
import { ApiError, apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { usePageName } from "@/lib/pageName";
import type { Proposal } from "@/lib/proposals";
import { recordPath, useRecordAddress, useRecordId } from "@/lib/recordPath";

export default function ProposalPage() {
  const { t } = useI18n();
  const id = useRecordId();
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [problem, setProblem] = useState<"" | "missing" | "failed">("");
  usePageName(proposal?.code);
  useRecordAddress("/appraisal/proposals", proposal);

  const load = useCallback(async () => {
    setProblem("");
    try {
      setProposal(await apiFetch<Proposal>(`/api/project-proposals/${id}/`));
    } catch (e) {
      // After a decision it may no longer be this person's to read.
      setProposal(null);
      setProblem(e instanceof ApiError && e.status === 404 ? "missing" : "failed");
    }
  }, [id]);
  useEffect(() => {
    load();
  }, [load]);

  return (
    <div>
      <Link href="/appraisal/proposals" className="small">
        <i className="bi bi-arrow-left me-1" aria-hidden />
        {t("proposals.title")}
      </Link>
      {problem === "failed" && <LoadFailed className="mt-3" text={t("proposals.error.open")} onRetry={load} />}
      {problem === "missing" && (
        <div className="alert alert-warning mt-3" role="alert">
          {t("This proposal does not exist, or it is not yours to read.")}
        </div>
      )}
      {!proposal && !problem && <p className="text-secondary mt-3">{t("common.loading")}</p>}
      {proposal && (
        <>
          <div className="d-flex flex-wrap align-items-start justify-content-between gap-2 mt-2 mb-3">
            <div>
              <h1 className="h3 fw-semibold mb-1">{proposal.title}</h1>
              <div className="text-secondary small">{proposal.code}</div>
            </div>
            <div className="d-flex gap-2">
              {proposal.can_edit && (
                <Link href={`/appraisal/proposals?edit=${proposal.id}`} className="btn btn-outline-secondary">
                  <i className="bi bi-pencil me-1" aria-hidden />
                  {t("proposals.edit")}
                </Link>
              )}
              {proposal.is_approved && (
                <Link href={recordPath("/implementation/projects", proposal.id, proposal.title)} className="btn btn-outline-secondary">
                  {t("Open the project")}
                </Link>
              )}
            </div>
          </div>
          <div className="card">
            <div className="card-body">
              <ProposalDetail proposal={proposal} onDecided={load} />
            </div>
          </div>
        </>
      )}
    </div>
  );
}
