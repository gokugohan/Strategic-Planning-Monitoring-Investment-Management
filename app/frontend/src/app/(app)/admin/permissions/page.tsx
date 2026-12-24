"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { ApiError, apiFetch } from "@/lib/api";
import type { Resource } from "@/lib/permissions";
import { useAsk } from "@/lib/ask";
import { useI18n } from "@/lib/i18n";

type Scope = "ministry" | "national";
type Rule = { actions: string; scope: Scope; own_only: boolean };
type Cell = Rule & { default: Rule; scopes: Scope[]; blocked: string; edit_only: boolean };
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
  { key: "indicator_review", label: "Review of indicator values", help: "Approving or returning values that others entered" },
  { key: "reporting_period", label: "Reporting periods", help: "Due dates, locks and edit grants" },
  { key: "proposal", label: "Project proposals", help: "Writing proposals, not approving them" },
  { key: "project_monitoring", label: "Project monitoring", help: "Dates, milestones and progress reports" },
  { key: "publication", label: "Publishing projects", help: "Putting approved projects on the public pages" },
  { key: "budget_config", label: "Budget framework", help: "Ceilings and funding sources" },
  { key: "budget_entry", label: "Budget entries", help: "Allocations, commitments and expenditures" },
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
  const { t } = useI18n();
  const { leave } = useAsk();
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
      .catch(() => setError(t("Could not load permissions. Only system administrators can see this page.")))
      .finally(() => setLoading(false));
  }, []);

  const role = roles.find((r) => r.code === selected);
  const changed = useMemo(
    () => (role ? RESOURCES.filter(({ key }) => draft[key] && !same(draft[key], role.rules[key])) : []),
    [role, draft],
  );
  const dirty = changed.length > 0;

  function clear() {
    setDraft({});
    setReason("");
    setError("");
    setNotice("");
  }

  function choose(code: string) {
    if (code === selected) return;
    leave(() => {
      clear();
      setSelected(code);
    });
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
      setNotice(t("Saved. The new permissions of \"{name}\" apply now.", { name: updated.name }));
    } catch (err) {
      setError((err instanceof ApiError && firstMessage(err.data)) || t("The changes could not be saved."));
    } finally {
      setSaving(false);
    }
  }

  const customised = role ? RESOURCES.some(({ key }) => !same(role.rules[key], role.rules[key].default)) : false;

  return (
    <div>
      <h1 className="h3 fw-semibold mb-1">{t("Roles & permissions")}</h1>
      <p className="text-body-secondary small mb-4">
        {t("What each role may create, edit and delete.")}{" "}
        <Link href="/admin/users">{t("Give roles to people")}</Link> · <Link href="/admin/workflows">{t("See who approves what")}</Link>
      </p>

      {error && !role && <LoadFailed text={error} />}
      {error && role && <div className="alert alert-danger" role="alert">{error}</div>}
      {notice && <div className="alert alert-success" role="status">{notice}</div>}
      {loading && <p className="text-body-secondary">{t("Loading…")}</p>}

      {role && (
        <div className="row g-4">
          <div className="col-lg-4 col-xl-3">
            <div className="list-group" aria-label={t("Roles")}>
              {roles.map((r) => (
                <button
                  key={r.code}
                  type="button"
                  className={`list-group-item list-group-item-action d-flex justify-content-between gap-2 ${r.code === selected ? "active" : ""}`}
                  aria-current={r.code === selected}
                  onClick={() => choose(r.code)}
                >
                  <span>
                    {t(`role.${r.code}`)}
                    {r.locked && <i className="bi bi-lock-fill ms-2 small" role="img" aria-label={t("Fixed")} />}
                  </span>
                  <span className="small text-nowrap">
                    {t(r.user_count === 1 ? "{n} user" : "{n} users", { n: r.user_count })}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <div className="col-lg-8 col-xl-9">
            <form className="card" onSubmit={save} data-filter data-unsaved={dirty ? "true" : undefined}>
              <div className="card-body">
                <div className="d-flex flex-wrap justify-content-between align-items-start gap-2">
                  <div>
                    <h2 className="h5 mb-1">{t(`role.${role.code}`)}</h2>
                    <p className="text-body-secondary small mb-1">{t(role.description)}</p>
                    <p className="small mb-0">
                      <span className="fw-semibold">{t("Can read:")}</span>{" "}
                      {role.code === "public_user"
                        ? t("only the public pages")
                        : role.national_scope
                          ? t("all ministries")
                          : t("their own ministry")}
                    </p>
                  </div>
                  {!role.locked && customised && (
                    <button type="button" className="btn btn-sm btn-outline-secondary" onClick={restoreDefaults}>
                      {t("Restore defaults")}
                    </button>
                  )}
                </div>
                {role.locked && (
                  <div className="alert alert-secondary small mt-3 mb-0">
                    <i className="bi bi-lock-fill me-2" aria-hidden="true" />
                    {role.code === "system_admin"
                      ? t("Fixed, so that administrators cannot lock themselves out.")
                      : t("Fixed: this role can never change data.")}
                  </div>
                )}
              </div>

              <div className="table-responsive">
                <table className="table align-middle mb-0">
                  <thead>
                    <tr>
                      <th scope="col">{t("Data")}</th>
                      {ACTIONS.map((a) => (
                        <th key={a.code} scope="col" className="text-center">{t(a.label)}</th>
                      ))}
                      <th scope="col">{t("Where")}</th>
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
                            <span className="fw-semibold">{t(label)}</span>
                            {!same(rule, cell.default) && (
                              <span className="badge text-bg-light border ms-2">{t("Not default")}</span>
                            )}
                            <span className="d-block small text-body-secondary">
                              {t((!role.locked && cell.blocked) || help)}
                            </span>
                          </th>
                          {ACTIONS.map((a) => (
                            <td key={a.code} className="text-center">
                              <input
                                type="checkbox"
                                className="form-check-input"
                                aria-label={`${t(a.label)}: ${t(label)}`}
                                checked={rule.actions.includes(a.code)}
                                disabled={fixed || (cell.edit_only && a.code !== "E")}
                                onChange={() => toggle(key, rule, a.code)}
                              />
                            </td>
                          ))}
                          <td style={{ minWidth: 190 }}>
                            {!rule.actions ? (
                              <span className="small text-body-secondary">
                                {role.code === "public_user" ? t("No access") : t("Read only")}
                              </span>
                            ) : (
                              <>
                                {cell.scopes.length > 1 && !fixed ? (
                                  <select
                                    className="form-select form-select-sm"
                                    aria-label={`${t("Where")}: ${t(label)}`}
                                    value={rule.scope}
                                    onChange={(e) => edit(key, { scope: e.target.value as Scope })}
                                  >
                                    <option value="ministry">{t("Own ministry")}</option>
                                    <option value="national">{t("All ministries")}</option>
                                  </select>
                                ) : (
                                  <span className="small">
                                    {rule.scope === "national" ? t("All ministries") : t("Own ministry")}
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
                                      {t("Edit and delete only their own")}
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
                    {t("Reason for the change (kept in the audit log)")}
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
                      {saving ? t("Saving…") : t("Save changes ({n})", { n: changed.length })}
                    </button>
                    <button type="button" className="btn btn-outline-secondary" disabled={saving} onClick={clear}>
                      {t("Cancel")}
                    </button>
                  </div>
                  <p className="small text-body-secondary mt-2 mb-0">
                    {t(role.user_count === 1 ? "Applies at once to {n} user. Screens already open show it after a reload." : "Applies at once to {n} users. Screens already open show it after a reload.", { n: role.user_count })}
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
