"use client";

import { useEffect, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

interface State {
  id: number;
  code: string;
  name: string;
  is_initial: boolean;
  is_final: boolean;
  is_approved: boolean;
}

interface Transition {
  id: number;
  code: string;
  name: string;
  source_state_code: string;
  target_state_code: string;
  required_roles: string[];
}

interface WorkflowDef {
  id: number;
  code: string;
  name: string;
  description: string;
  entity_type: string;
  is_active: boolean;
  states: State[];
  transitions: Transition[];
}

export default function AdminWorkflowsPage() {
  const { t } = useI18n();
  const [workflows, setWorkflows] = useState<WorkflowDef[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<Paginated<WorkflowDef>>("/api/portal/workflows/")
      .then((d) => setWorkflows(d.results))
      .catch(() => setError("Failed to load (admin access required)."))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="h4 fw-semibold mb-3">
        <i className="bi bi-diagram-2 me-2" />
        {t("nav.adminWorkflows")}
      </h1>
      <p className="text-secondary small">
        Configured approval workflows (read-only). States and transitions are seeded; editing UI
        is a future enhancement.
      </p>

      {error && <div className="alert alert-danger py-2 small">{error}</div>}
      {loading && <p className="text-secondary small">{t("common.loading")}</p>}

      {workflows.map((wf) => (
        <div key={wf.id} className="card mb-4">
          <div className="card-header bg-light d-flex justify-content-between align-items-center">
            <span className="fw-semibold">{wf.name}</span>
            <span className={`badge ${wf.is_active ? "bg-success" : "bg-secondary"}`}>
              {wf.is_active ? "active" : "inactive"}
            </span>
          </div>
          <div className="card-body">
            <p className="small text-secondary">
              <code>{wf.code}</code> · entity: <code>{wf.entity_type}</code>
            </p>

            <h3 className="h6 text-uppercase text-secondary mt-3">States</h3>
            <div className="d-flex flex-wrap gap-2 mb-3">
              {wf.states.map((s) => (
                <span
                  key={s.id}
                  className={`badge ${
                    s.is_approved
                      ? "bg-success"
                      : s.is_final
                        ? "bg-danger"
                        : s.is_initial
                          ? "bg-secondary"
                          : "bg-info text-dark"
                  }`}
                >
                  {s.name}
                </span>
              ))}
            </div>

            <h3 className="h6 text-uppercase text-secondary">Transitions</h3>
            <div className="table-responsive">
              <table className="table table-sm align-middle mb-0">
                <thead className="table-light">
                  <tr>
                    <th>Action</th>
                    <th>From</th>
                    <th>To</th>
                    <th>Allowed roles</th>
                  </tr>
                </thead>
                <tbody>
                  {wf.transitions.map((tr) => (
                    <tr key={tr.id}>
                      <td className="fw-medium">{tr.name}</td>
                      <td className="text-secondary">{tr.source_state_code}</td>
                      <td className="text-secondary">{tr.target_state_code}</td>
                      <td>
                        {(tr.required_roles || []).map((r) => (
                          <span key={r} className="badge bg-light text-dark border me-1">
                            {r}
                          </span>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
