"use client";

import { useCallback, useEffect, useState } from "react";

import { WorkflowCard, type Workflow } from "@/components/WorkflowCard";
import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function AdminWorkflowsPage() {
  const { t } = useI18n();
  const [workflows, setWorkflows] = useState<Workflow[] | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(
    () =>
      apiFetch<Paginated<Workflow>>("/api/portal/workflows/?page_size=100")
        .then((d) => setWorkflows(d.results))
        .catch(() => setFailed(true)),
    [],
  );
  useEffect(() => {
    load();
  }, [load]);

  return (
    <div>
      <h1 className="h3 mb-1">{t("nav.adminWorkflows")}</h1>
      <p className="text-secondary">
        {t("The steps a record goes through and who may take each step.")}
      </p>
      {failed && <div className="alert alert-danger" role="alert">{t("c.loadFailed")}</div>}
      {!workflows && !failed && <p className="text-secondary">{t("c.loading")}</p>}
      {workflows?.map((wf) => (
        // A new version starts again from what is stored.
        <WorkflowCard key={`${wf.id} ${wf.version}`} workflow={wf} onSaved={load} />
      ))}
    </div>
  );
}
