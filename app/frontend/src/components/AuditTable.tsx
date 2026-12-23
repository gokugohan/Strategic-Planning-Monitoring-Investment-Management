"use client";

import { useI18n } from "@/lib/i18n";

export interface AuditEntry {
  id: number;
  actor: string | null;
  actor_name: string;
  actor_email?: string;
  action: string;
  entity: string;
  entity_id: string;
  changes: Record<string, unknown>;
  reason: string;
  ip_address: string | null;
  created_at: string;
}

export const AUDIT_ACTIONS: Record<string, string> = {
  create: "Created",
  update: "Changed",
  delete: "Moved to recycle bin",
  restore: "Restored",
  hard_delete: "Deleted for good",
  login: "Signed in",
  login_failed: "Sign-in failed",
  logout: "Signed out",
  locked: "Sign-in locked",
  download: "Downloaded",
  export: "Exported",
};

const WARN = new Set(["delete", "hard_delete", "login_failed", "locked"]);

/** "proposals.ProjectProposal" -> "Project Proposal" */
const recordName = (entity: string) =>
  (entity.split(".").pop() ?? entity).replace(/([a-z])([A-Z])/g, "$1 $2");

const text = (value: unknown): string => {
  if (value === null || value === undefined || value === "") return "—";
  return typeof value === "object" ? JSON.stringify(value) : String(value);
};

function Changes({ changes }: { changes: Record<string, unknown> }) {
  const { t } = useI18n();
  const rows = Object.entries(changes ?? {});
  if (!rows.length) return <span className="text-secondary">—</span>;
  const shown = (
    <dl className="audit-changes mb-0">
      {rows.map(([field, value]) => {
        const diff = (value ?? {}) as Record<string, unknown>;
        const isDiff = typeof value === "object" && value !== null;
        return (
          <div key={field}>
            <dt>{field}</dt>
            <dd>
              {isDiff && ("from" in diff || "to" in diff) ? (
                <>
                  {"from" in diff && <del>{text(diff.from)}</del>} <span aria-hidden>→</span>{" "}
                  <span className="fw-medium">{text(diff.to)}</span>
                </>
              ) : isDiff && (Array.isArray(diff.added) || Array.isArray(diff.removed)) ? (
                <>
                  {Array.isArray(diff.added) && <span>+ {diff.added.join(", ")} </span>}
                  {Array.isArray(diff.removed) && <del>{diff.removed.join(", ")}</del>}
                </>
              ) : (
                text(value)
              )}
            </dd>
          </div>
        );
      })}
    </dl>
  );
  if (rows.length <= 3) return shown;
  return (
    <details>
      <summary>{t("{n} fields", { n: rows.length })}</summary>
      {shown}
    </details>
  );
}

/** Audit entries. `own`: a person's own activity, without the person column. */
export function AuditTable({ entries, own }: { entries: AuditEntry[]; own?: boolean }) {
  const { t } = useI18n();
  return (
    <div className="table-responsive" tabIndex={0} role="region" aria-label={t("Audit log")}>
      <table className="table align-top mb-0">
        <thead>
          <tr>
            <th>{t("Time")}</th>
            {!own && <th>{t("Person")}</th>}
            <th>{t("Action")}</th>
            <th>{t("Record")}</th>
            <th>{t("Changes")}</th>
            <th>{t("IP address")}</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((e) => (
            <tr key={e.id}>
              <td className="text-nowrap">
                {new Date(e.created_at).toLocaleString("en-GB", { dateStyle: "short", timeStyle: "medium" })}
              </td>
              {!own && (
                <td>
                  <div>{e.actor_name || t("System")}</div>
                  <div className="small text-secondary">{e.actor_email || e.actor}</div>
                </td>
              )}
              <td>
                <span className={`badge ${WARN.has(e.action) ? "badge-soft-danger" : "badge-soft-secondary"}`}>
                  {t(AUDIT_ACTIONS[e.action] ?? e.action)}
                </span>
              </td>
              <td>
                {recordName(e.entity)}
                {e.entity_id && <span className="text-secondary"> #{e.entity_id}</span>}
              </td>
              <td className="small">
                <Changes changes={e.changes} />
                {e.reason && (
                  <div className="mt-1">
                    {t("c.reason")}: {e.reason}
                  </div>
                )}
              </td>
              <td className="small text-nowrap">{e.ip_address || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
