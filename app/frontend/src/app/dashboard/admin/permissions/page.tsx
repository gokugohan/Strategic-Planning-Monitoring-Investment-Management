"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { ApiError, apiFetch } from "@/lib/api";
import type { Resource } from "@/lib/permissions";

type Scope = "ministry" | "national";
type Rule = { actions: string; scope: Scope; own_only: boolean };
type Cell = Rule & { default: Rule; scopes: Scope[]; blocked: string };
type Role = {
  code: string;
  name: string;
  description: string;
  national_scope: boolean;
  locked: boolean;
  user_count: number;
  rules: Record<Resource, Cell>;
};

const RESOURCES: { key: Resource; label: string; help: string }[] = [
  { key: "planning", label: "Strategic goals", help: "Goals, outcomes and objectives" },
  { key: "program", label: "Programmes", help: "Government programmes" },
  { key: "goal_monitoring", label: "Goal monitoring", help: "Milestones and progress updates of goals" },
  { key: "indicator", label: "Indicators", help: "Definitions, baselines and targets" },
  { key: "indicator_value", label: "Indicator values", help: "Data entry, import and offline collection" },
  { key: "reporting_period", label: "Reporting periods", help: "Due dates, locks and edit grants" },
  { key: "proposal", label: "Project proposals", help: "Writing proposals, not approving them" },
  { key: "project_monitoring", label: "Project monitoring", help: "Dates, milestones and progress reports" },
  { key: "budget_config", label: "Budget framework", help: "Ceilings and funding sources" },
  { key: "budget_entry", label: "Budget entries", help: "Allocations and expenditures" },
  { key: "document", label: "Documents", help: "Uploads and new versions" },
];

const ACTIONS = [
  { code: "C", label: "Create" },
  { code: "E", label: "Edit" },
  { code: "D", label: "Delete" },
];

const plain = (r: Rule): Rule => ({ actions: r.actions, scope: r.scope, own_only: r.own_only });
/** Scope and "own only" mean nothing while no action is allowed. */
const same = (a: Rule, b: Rule) =>
  a.actions === b.actions && (!a.actions || (a.scope === b.scope && a.own_only === b.own_only));

function firstMessage(data: unknown): string {
  if (typeof data === "string") return data;
  if (data && typeof data === "object") {
    for (const value of Object.values(data)) {
      const message = firstMessage(value);
      if (message) return message;
    }
  }
  return "";
}

export default function PermissionsPage() {
  const [roles, setRoles] = useState<Role[]>([]);
  const [ownOnly, setOwnOnly] = useState<string[]>([]);
  const [selected, setSelected] = useState("");
  const [draft, setDraft] = useState<Partial<Record<Resource, Rule>>>({});
  const [reason, setReason] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    apiFetch<{ roles: Role[]; own_only_resources: string[] }>("/api/portal/role-permissions/")
      .then((d) => {
        setRoles(d.roles);
        setOwnOnly(d.own_only_resources);
        setSelected((d.roles.find((r) => !r.locked) ?? d.roles[0])?.code ?? "");
      })
      .catch(() => setError("Could not load permissions. Only system administrators can see this page."))
      .finally(() => setLoading(false));
  }, []);

  const role = roles.find((r) => r.code === selected);
  const changed = useMemo(
    () => (role ? RESOURCES.filter(({ key }) => draft[key] && !same(draft[key], role.rules[key])) : []),
    [role, draft],
  );
  const dirty = changed.length > 0;

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  function clear() {
    setDraft({});
    setReason("");
    setError("");
    setNotice("");
  }

  function choose(code: string) {
    if (code === selected) return;
    if (dirty && !window.confirm("Discard the changes you have not saved?")) return;
    clear();
    setSelected(code);
  }

  function edit(key: Resource, patch: Partial<Rule>) {
    if (!role) return;
    setNotice("");
    setDraft((d) => ({ ...d, [key]: { ...plain(d[key] ?? role.rules[key]), ...patch } }));
  }

  function toggle(key: Resource, rule: Rule, action: string) {
    const on = rule.actions.includes(action);
    edit(key, {
      actions: ACTIONS.map((a) => a.code)
        .filter((c) => (c === action ? !on : rule.actions.includes(c)))
        .join(""),
    });
  }

  function restoreDefaults() {
    if (!role) return;
    setNotice("");
    setDraft(Object.fromEntries(RESOURCES.map(({ key }) => [key, plain(role.rules[key].default)])));
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!role) return;
    setSaving(true);
    setError("");
    try {
      const updated = await apiFetch<Role>(`/api/portal/role-permissions/${role.code}/`, {
        method: "PUT",
        body: JSON.stringify({ reason, rules: Object.fromEntries(changed.map(({ key }) => [key, draft[key]])) }),
      });
      setRoles((all) => all.map((r) => (r.code === updated.code ? updated : r)));
      clear();
      setNotice(`Saved. The new permissions of "${updated.name}" apply now.`);
    } catch (err) {
      setError((err instanceof ApiError && firstMessage(err.data)) || "The changes could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  const customised = role ? RESOURCES.some(({ key }) => !same(role.rules[key], role.rules[key].default)) : false;

  return (
    <div>
      <h1 className="h3 fw-semibold mb-1">Roles &amp; permissions</h1>
      <p className="text-body-secondary small mb-4">
        What each role may create, edit and delete. Assign roles to people under{" "}
        <Link href="/dashboard/admin/users">Users</Link>. Who approves what is set in{" "}
        <Link href="/dashboard/admin/workflows">Workflows</Link>.
      </p>

      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      {notice && <div className="alert alert-success" role="status">{notice}</div>}
      {loading && <p className="text-body-secondary">Loading…</p>}

      {role && (
        <div className="row g-4">
          <div className="col-lg-4 col-xl-3">
            <div className="list-group" aria-label="Roles">
              {roles.map((r) => (
                <button
                  key={r.code}
                  type="button"
                  className={`list-group-item list-group-item-action d-flex justify-content-between gap-2 ${r.code === selected ? "active" : ""}`}
                  aria-current={r.code === selected}
                  onClick={() => choose(r.code)}
                >
                  <span>
                    {r.name}
                    {r.locked && <i className="bi bi-lock-fill ms-2 small" role="img" aria-label="Fixed" />}
                  </span>
                  <span className="small text-nowrap opacity-75">
                    {r.user_count} {r.user_count === 1 ? "user" : "users"}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <div className="col-lg-8 col-xl-9">
            <form className="card" onSubmit={save}>
              <div className="card-body">
                <div className="d-flex flex-wrap justify-content-between align-items-start gap-2">
                  <div>
                    <h2 className="h5 mb-1">{role.name}</h2>
                    <p className="text-body-secondary small mb-1">{role.description}</p>
                    <p className="small mb-0">
                      <span className="fw-semibold">Can read:</span>{" "}
                      {role.code === "public_user"
                        ? "only the public portal"
                        : role.national_scope
                          ? "all ministries"
                          : "their own ministry"}
                    </p>
                  </div>
                  {!role.locked && customised && (
                    <button type="button" className="btn btn-sm btn-outline-secondary" onClick={restoreDefaults}>
                      Restore defaults
                    </button>
                  )}
                </div>
                {role.locked && (
                  <div className="alert alert-secondary small mt-3 mb-0">
                    <i className="bi bi-lock-fill me-2" aria-hidden="true" />
                    {role.code === "system_admin"
                      ? "Fixed, so that administrators cannot lock themselves out."
                      : "Fixed: this role can never change data."}
                  </div>
                )}
              </div>

              <div className="table-responsive">
                <table className="table align-middle mb-0">
                  <thead>
                    <tr>
                      <th scope="col">Data</th>
                      {ACTIONS.map((a) => (
                        <th key={a.code} scope="col" className="text-center">{a.label}</th>
                      ))}
                      <th scope="col">Where</th>
                    </tr>
                  </thead>
                  <tbody>
                    {RESOURCES.map(({ key, label, help }) => {
                      const cell = role.rules[key];
                      const rule = draft[key] ?? cell;
                      const fixed = role.locked || !!cell.blocked || saving;
                      return (
                        <tr key={key} className={changed.some((c) => c.key === key) ? "table-warning" : undefined}>
                          <th scope="row" className="fw-normal">
                            <span className="fw-semibold">{label}</span>
                            {!same(rule, cell.default) && (
                              <span className="badge text-bg-light border ms-2">Not default</span>
                            )}
                            <span className="d-block small text-body-secondary">
                              {(!role.locked && cell.blocked) || help}
                            </span>
                          </th>
                          {ACTIONS.map((a) => (
                            <td key={a.code} className="text-center">
                              <input
                                type="checkbox"
                                className="form-check-input"
                                aria-label={`${a.label}: ${label}`}
                                checked={rule.actions.includes(a.code)}
                                disabled={fixed}
                                onChange={() => toggle(key, rule, a.code)}
                              />
                            </td>
                          ))}
                          <td style={{ minWidth: 190 }}>
                            {!rule.actions ? (
                              <span className="small text-body-secondary">
                                {role.code === "public_user" ? "No access" : "Read only"}
                              </span>
                            ) : (
                              <>
                                {cell.scopes.length > 1 && !fixed ? (
                                  <select
                                    className="form-select form-select-sm"
                                    aria-label={`Where: ${label}`}
                                    value={rule.scope}
                                    onChange={(e) => edit(key, { scope: e.target.value as Scope })}
                                  >
                                    <option value="ministry">Own ministry</option>
                                    <option value="national">All ministries</option>
                                  </select>
                                ) : (
                                  <span className="small">
                                    {rule.scope === "national" ? "All ministries" : "Own ministry"}
                                  </span>
                                )}
                                {ownOnly.includes(key) && !role.locked && (
                                  <div className="form-check small mt-1 mb-0">
                                    <input
                                      id={`own-${key}`}
                                      type="checkbox"
                                      className="form-check-input"
                                      checked={rule.own_only}
                                      disabled={fixed}
                                      onChange={(e) => edit(key, { own_only: e.target.checked })}
                                    />
                                    <label className="form-check-label" htmlFor={`own-${key}`}>
                                      Edit and delete only their own
                                    </label>
                                  </div>
                                )}
                              </>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {dirty && (
                <div className="card-footer">
                  <label className="form-label small fw-semibold" htmlFor="reason">
                    Reason for the change (kept in the audit log)
                  </label>
                  <div className="d-flex flex-wrap gap-2">
                    <input
                      id="reason"
                      className="form-control flex-grow-1 w-auto"
                      required
                      maxLength={500}
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                    />
                    <button type="submit" className="btn btn-primary" disabled={saving || !reason.trim()}>
                      {saving ? "Saving…" : `Save ${changed.length} ${changed.length === 1 ? "change" : "changes"}`}
                    </button>
                    <button type="button" className="btn btn-outline-secondary" disabled={saving} onClick={clear}>
                      Cancel
                    </button>
                  </div>
                  <p className="small text-body-secondary mt-2 mb-0">
                    Applies at once to {role.user_count} {role.user_count === 1 ? "user" : "users"}. Screens already
                    open show it after a reload.
                  </p>
                </div>
              )}
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
