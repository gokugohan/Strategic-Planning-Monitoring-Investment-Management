"use client";

import { useEffect, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { workflowName } from "@/lib/proposalText";

interface State {
  id: number;
  code: string;
  name: string;
}
interface Transition {
  id: number;
  code: string;
  name: string;
  source_state_code: string;
  target_state_code: string;
  required_roles: string[];
  comment_required: boolean;
}
interface Workflow {
  id: number;
  code: string;
  name: string;
  is_active: boolean;
  states: State[];
  transitions: Transition[];
}

export default function AdminWorkflowsPage() {
  const { t, locale } = useI18n();
  const [workflows, setWorkflows] = useState<Workflow[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    apiFetch<Paginated<Workflow>>("/api/portal/workflows/?page_size=100")
      .then((d) => setWorkflows(d.results))
      .catch(() => setFailed(true));
  }, []);

  return (
    <div>
      <h1 className="h3 mb-1">{t("nav.adminWorkflows")}</h1>
      <p className="text-secondary">
        {t("The steps a record goes through and who may take each step. A superuser changes them in the administration console.")}
      </p>
      {failed && <div className="alert alert-danger" role="alert">{t("c.loadFailed")}</div>}
      {!workflows && !failed && <p className="text-secondary">{t("c.loading")}</p>}

      {workflows?.map((wf) => {
        const state = (code: string) =>
          workflowName(locale, "state", code, wf.states.find((s) => s.code === code)?.name ?? code);
        return (
          <section key={wf.id} className="card mb-4">
            <div className="card-body d-flex justify-content-between align-items-center">
              <h2 className="h5 mb-0">{wf.name}</h2>
              <span className={`badge ${wf.is_active ? "badge-soft-success" : "badge-soft-secondary"}`}>
                {t(wf.is_active ? "c.active" : "c.inactive")}
              </span>
            </div>
            <div className="table-responsive" tabIndex={0} role="region" aria-label={wf.name}>
              <table className="table align-middle mb-0">
                <thead>
                  <tr>
                    <th>{t("Step")}</th>
                    <th>{t("From status")}</th>
                    <th>{t("To status")}</th>
                    <th>{t("Who")}</th>
                    <th>{t("Comment")}</th>
                  </tr>
                </thead>
                <tbody>
                  {wf.transitions.map((step) => (
                    <tr key={step.id}>
                      <td className="fw-medium">{workflowName(locale, "step", step.code, step.name)}</td>
                      <td>{state(step.source_state_code)}</td>
                      <td>{state(step.target_state_code)}</td>
                      <td>{(step.required_roles ?? []).map((role) => t(`role.${role}`)).join(", ") || "—"}</td>
                      <td>{t(step.comment_required ? "c.required" : "c.optional")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
    </div>
  );
}
