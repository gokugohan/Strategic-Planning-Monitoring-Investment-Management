"use client";

/*
 * One workflow: its statuses and steps, and a draft of changes to them. The
 * server checks the whole draft and saves it only if it is sound.
 */

import { useState } from "react";

import { Confirm, Modal } from "@/components/Modal";
import { ApiError, apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";
import { workflowName } from "@/lib/proposalText";

interface Problem {
  code: string;
  name: string;
}

export interface Workflow {
  id: number;
  name: string;
  is_active: boolean;
  version: string;
  states: { id: number; code: string; name: string; is_initial: boolean; is_final: boolean; is_approved: boolean }[];
  transitions: {
    id: number;
    code: string;
    name: string;
    source_state_code: string;
    target_state_code: string;
    required_roles: string[];
    maker_allowed: boolean;
    comment_required: boolean;
  }[];
  problems: Problem[];
  in_use: Record<string, number>;
  author_roles: string[];
  review_roles: string[];
}

interface Status {
  code: string;
  name: string;
  fixed: boolean;
  initial: boolean;
  final: boolean;
  approved: boolean;
}

interface Step {
  key: string;
  id: number | null;
  code: string;
  name: string;
  source: string;
  target: string;
  roles: string[];
  author: boolean;
  comment: boolean;
}

/** What is wrong with a workflow; {name} is the status or step. */
const PROBLEMS: Record<string, string> = {
  same_name: "Two statuses have the name “{name}”.",
  unknown_status: "The step “{name}” starts or ends at a status that is not in the list.",
  same_step: "The step “{name}” leads nowhere new: another step already joins these statuses.",
  after_final: "The step “{name}” starts at a final status.",
  no_role: "Nobody may take the step “{name}”. Choose at least one role.",
  author_decides: "The step “{name}” is taken by the author, so it cannot lead to a decision.",
  author_role: "The step “{name}” belongs to the author; choose only roles that write proposals.",
  review_role: "The step “{name}” is a review; choose only roles that review.",
  approver_only: "The step “{name}” gives final approval, so only the Approver may take it.",
  comment_needed: "The step “{name}” rejects or asks for a correction, so the comment must stay required.",
  no_approval: "No path leads to approval.",
  not_reached: "No path leads to the status “{name}”.",
  dead_end: "From the status “{name}” no path leads to approval.",
  nobody: "Proposals wait at “{name}”, and no active account could take the next step.",
  fixed_status: "The status “{name}” belongs to every workflow and cannot be removed.",
  in_use: "Proposals are at “{name}” now, so it cannot be removed.",
  author_step: "The step “{name}” tells who the author is, so it cannot be removed or moved to another status.",
};

const draftOf = (wf: Workflow) => ({
  states: wf.states.map<Status>((s) => ({
    code: s.code,
    name: s.name,
    fixed: s.is_initial || s.is_final,
    initial: s.is_initial,
    final: s.is_final,
    approved: s.is_approved,
  })),
  steps: wf.transitions.map<Step>((s) => ({
    key: `s${s.id}`,
    id: s.id,
    code: s.code,
    name: s.name,
    source: s.source_state_code,
    target: s.target_state_code,
    roles: s.required_roles ?? [],
    author: s.maker_allowed,
    comment: s.comment_required,
  })),
});

export function WorkflowCard({ workflow, onSaved }: { workflow: Workflow; onSaved: () => Promise<unknown> }) {
  const { t, locale } = useI18n();
  const [draft, setDraft] = useState<ReturnType<typeof draftOf> | null>(null);
  const [counter, setCounter] = useState(1);
  const [step, setStep] = useState<Step | null>(null);
  const [status, setStatus] = useState<{ code: string | null; name: string; after: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const [reason, setReason] = useState("");
  const [problems, setProblems] = useState<Problem[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const { states, steps } = draft ?? draftOf(workflow);
  const editing = draft !== null;
  const stateName = (code: string) =>
    workflowName(locale, "state", code, states.find((s) => s.code === code)?.name ?? code);
  const stepName = (s: Step) => workflowName(locale, "step", s.code, s.name);
  /** Rejections and corrections always say why. */
  const mustExplain = (s: Step) => {
    const target = states.find((x) => x.code === s.target);
    if (s.author || !target) return false;
    return (target.final && !target.approved) || steps.some((x) => x.author && x.source === s.target);
  };
  const approves = (s: Step) => Boolean(states.find((x) => x.code === s.target)?.approved);

  function change(next: Partial<ReturnType<typeof draftOf>>) {
    setDraft({ states, steps, ...next });
    setProblems(null);
    setError("");
  }

  function move(index: number, by: number) {
    const next = [...states];
    const [item] = next.splice(index, 1);
    next.splice(index + by, 0, item);
    change({ states: next });
  }

  async function send(checkOnly: boolean) {
    setBusy(true);
    setError("");
    try {
      const answer = await apiFetch<{ problems: Problem[] }>(`/api/portal/workflows/${workflow.id}/design/`, {
        method: "PUT",
        body: JSON.stringify({
          version: workflow.version,
          reason,
          check_only: checkOnly,
          states: states.map(({ code, name }) => ({ code, name })),
          transitions: steps.map((s) => ({
            id: s.id,
            name: s.name,
            source: s.source,
            target: s.target,
            required_roles: approves(s) ? ["approver"] : s.roles,
            comment_required: s.comment || mustExplain(s),
          })),
        }),
      });
      if (checkOnly) setProblems(answer.problems);
      else await onSaved();
    } catch (e) {
      const data = e instanceof ApiError ? (e.data as { problems?: Problem[] } | null) : null;
      if (data?.problems) {
        setProblems(data.problems);
        setSaving(false);
      } else setError(errorText(e, t("c.saveFailed")));
    } finally {
      setBusy(false);
    }
  }

  function applyStep(value: Step) {
    change({
      steps: value.key ? steps.map((s) => (s.key === value.key ? value : s)) : [...steps, { ...value, key: `n${counter}` }],
    });
    setCounter(counter + 1);
    setStep(null);
  }

  function applyStatus() {
    if (!status) return;
    if (status.code) change({ states: states.map((s) => (s.code === status.code ? { ...s, name: status.name } : s)) });
    else {
      const at = states.findIndex((s) => s.code === status.after) + 1;
      const added: Status = { code: `new-${counter}`, name: status.name, fixed: false, initial: false, final: false, approved: false };
      change({ states: [...states.slice(0, at), added, ...states.slice(at)] });
      setCounter(counter + 1);
    }
    setStatus(null);
  }

  const shownProblems = problems ?? (editing ? [] : workflow.problems);
  const intermediate = states.filter((s) => !s.final);

  return (
    <section className="card mb-4" data-unsaved={editing ? "true" : undefined}>
      <div className="card-body d-flex flex-wrap gap-2 justify-content-between align-items-center">
        <h2 className="h5 mb-0">
          {workflow.name}{" "}
          <span className={`badge align-middle ${workflow.is_active ? "badge-soft-success" : "badge-soft-secondary"}`}>
            {t(workflow.is_active ? "c.active" : "c.inactive")}
          </span>
        </h2>
        {editing ? (
          <div className="d-flex flex-wrap gap-2">
            <button type="button" className="btn btn-outline-secondary" onClick={() => { setDraft(null); setProblems(null); setError(""); }}>
              {t("c.cancel")}
            </button>
            <button type="button" className="btn btn-outline-secondary" disabled={busy} onClick={() => send(true)}>
              {t("Check workflow")}
            </button>
            <button type="button" className="btn btn-primary" disabled={busy} onClick={() => { setError(""); setSaving(true); }}>
              {t("Save changes")}
            </button>
          </div>
        ) : (
          <button type="button" className="btn btn-outline-secondary" onClick={() => setDraft(draftOf(workflow))}>
            {t("Change workflow")}
          </button>
        )}
      </div>

      {(editing || shownProblems.length > 0) && (
        <div className="px-4 pb-3">
          {editing && (
            <p className="small text-secondary mb-2">
              {t("Nothing changes until you save. Proposals in progress continue with the new steps. The author can never review, corrections and rejections always need a comment, and only the Approver gives final approval.")}
            </p>
          )}
          {error && !saving && <div className="alert alert-danger py-2 mb-0" role="alert">{error}</div>}
          {problems?.length === 0 && (
            <div className="alert alert-success py-2 mb-0" role="status">{t("The workflow is sound and can be saved.")}</div>
          )}
          {shownProblems.length > 0 && (
            <div className="alert alert-warning py-2 mb-0" role="alert">
              <ul className="mb-0 ps-3">
                {shownProblems.map((p, i) => (
                  <li key={i}>{t(PROBLEMS[p.code] ?? p.code, { name: p.name })}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {editing && (
        <div className="px-4 pb-4">
          <div className="d-flex justify-content-between align-items-center mb-2">
            <h3 className="h6 mb-0">{t("Statuses")}</h3>
            <button
              type="button"
              className="btn btn-sm btn-outline-secondary"
              onClick={() => setStatus({ code: null, name: "", after: intermediate[intermediate.length - 1].code })}
            >
              <i className="bi bi-plus-lg me-1" aria-hidden />
              {t("New status")}
            </button>
          </div>
          <ol className="list-group">
            {states.map((s, i) => (
              <li key={s.code} className="list-group-item d-flex flex-wrap align-items-center gap-2 py-1">
                <span className="me-auto">
                  {stateName(s.code)}
                  {workflow.in_use[s.code] > 0 && (
                    <span className="small text-secondary ms-2">{t("Proposals here now: {n}", { n: workflow.in_use[s.code] })}</span>
                  )}
                </span>
                <span className="text-nowrap">
                  <button type="button" className="btn btn-sm btn-link" disabled={i === 0} onClick={() => move(i, -1)} aria-label={t("Move {name} up", { name: stateName(s.code) })}>
                    <i className="bi bi-arrow-up" aria-hidden />
                  </button>
                  <button type="button" className="btn btn-sm btn-link" disabled={i === states.length - 1} onClick={() => move(i, 1)} aria-label={t("Move {name} down", { name: stateName(s.code) })}>
                    <i className="bi bi-arrow-down" aria-hidden />
                  </button>
                  <button type="button" className="btn btn-sm btn-link" onClick={() => setStatus({ code: s.code, name: s.name, after: "" })}>
                    {t("Rename")}<span className="visually-hidden"> {stateName(s.code)}</span>
                  </button>
                  {!s.fixed && (
                    <button
                      type="button"
                      className="btn btn-sm btn-link text-danger"
                      onClick={() =>
                        change({
                          states: states.filter((x) => x.code !== s.code),
                          // The author's own steps stay; the check says where they must lead.
                          steps: steps.filter((x) => x.author || (x.source !== s.code && x.target !== s.code)),
                        })
                      }
                    >
                      {t("c.delete")}<span className="visually-hidden"> {stateName(s.code)}</span>
                    </button>
                  )}
                </span>
              </li>
            ))}
          </ol>
          <div className="d-flex justify-content-between align-items-center mt-4">
            <h3 className="h6 mb-0">{t("Steps")}</h3>
            <button
              type="button"
              className="btn btn-sm btn-outline-secondary"
              onClick={() => setStep({ key: "", id: null, code: "", name: "", source: "", target: "", roles: [], author: false, comment: false })}
            >
              <i className="bi bi-plus-lg me-1" aria-hidden />
              {t("New step")}
            </button>
          </div>
        </div>
      )}

      <div className="table-responsive" tabIndex={0} role="region" aria-label={workflow.name}>
        <table className="table align-middle mb-0">
          <thead>
            <tr>
              <th>{t("Step")}</th>
              <th>{t("From status")}</th>
              <th>{t("To status")}</th>
              <th>{t("Who")}</th>
              <th>{t("Comment")}</th>
              {editing && <th className="text-end">{t("c.actions")}</th>}
            </tr>
          </thead>
          <tbody>
            {[...steps]
              .sort((a, b) => states.findIndex((s) => s.code === a.source) - states.findIndex((s) => s.code === b.source))
              .map((s) => (
                <tr key={s.key}>
                  <td className="fw-medium">{stepName(s)}</td>
                  <td>{stateName(s.source)}</td>
                  <td>{stateName(s.target)}</td>
                  <td>{(approves(s) ? ["approver"] : s.roles).map((role) => t(`role.${role}`)).join(", ") || "—"}</td>
                  <td>{t(s.comment || mustExplain(s) ? "c.required" : "c.optional")}</td>
                  {editing && (
                    <td className="text-end text-nowrap">
                      <button type="button" className="btn btn-sm btn-link" onClick={() => setStep(s)}>
                        {t("c.edit")}<span className="visually-hidden"> {stepName(s)}</span>
                      </button>
                      {!s.author && (
                        <button type="button" className="btn btn-sm btn-link text-danger" onClick={() => change({ steps: steps.filter((x) => x.key !== s.key) })}>
                          {t("c.delete")}<span className="visually-hidden"> {stepName(s)}</span>
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
          </tbody>
        </table>
      </div>

      {status && (
        <Modal title={t(status.code ? "Rename" : "New status")} onClose={() => setStatus(null)}>
          <form onSubmit={(e) => { e.preventDefault(); applyStatus(); }}>
            <label className="form-label" htmlFor="wf-status">{t("c.name")}</label>
            <input id="wf-status" required maxLength={255} className="form-control" value={status.name} onChange={(e) => setStatus({ ...status, name: e.target.value })} />
            <div className="form-text">{t("A name you enter is shown as it is in every language.")}</div>
            {!status.code && (
              <>
                <label className="form-label mt-3" htmlFor="wf-after">{t("After the status")}</label>
                <select id="wf-after" className="form-select" value={status.after} onChange={(e) => setStatus({ ...status, after: e.target.value })}>
                  {intermediate.map((s) => <option key={s.code} value={s.code}>{stateName(s.code)}</option>)}
                </select>
                <div className="form-text">{t("Then add the steps that lead to it and on from it.")}</div>
              </>
            )}
            <div className="d-flex justify-content-end gap-2 mt-3">
              <button type="button" className="btn btn-outline-secondary" onClick={() => setStatus(null)}>{t("c.cancel")}</button>
              <button type="submit" className="btn btn-primary">{t("Apply")}</button>
            </div>
          </form>
        </Modal>
      )}

      {step && (
        <Modal title={t(step.key ? "Edit step" : "New step")} onClose={() => setStep(null)}>
          <form onSubmit={(e) => { e.preventDefault(); applyStep(step); }}>
            <div className="row g-3">
              <div className="col-12">
                <label className="form-label" htmlFor="wf-step">{t("c.name")}</label>
                <input id="wf-step" required maxLength={255} className="form-control" value={step.name} onChange={(e) => setStep({ ...step, name: e.target.value })} />
              </div>
              <div className="col-sm-6">
                <label className="form-label" htmlFor="wf-source">{t("From status")}</label>
                <select id="wf-source" required disabled={step.author} className="form-select" value={step.source} onChange={(e) => setStep({ ...step, source: e.target.value })}>
                  <option value="">{t("c.select")}</option>
                  {intermediate.map((s) => <option key={s.code} value={s.code}>{stateName(s.code)}</option>)}
                </select>
              </div>
              <div className="col-sm-6">
                <label className="form-label" htmlFor="wf-target">{t("To status")}</label>
                <select id="wf-target" required className="form-select" value={states.some((s) => s.code === step.target) ? step.target : ""} onChange={(e) => setStep({ ...step, target: e.target.value })}>
                  <option value="">{t("c.select")}</option>
                  {states.filter((s) => !s.initial && !(step.author && s.final)).map((s) => <option key={s.code} value={s.code}>{stateName(s.code)}</option>)}
                </select>
              </div>
              <fieldset className="col-12">
                <legend className="form-label fs-6 mb-1">{t("Who")}</legend>
                {approves(step) ? (
                  <p className="small text-secondary mb-0">{t("Only the Approver gives final approval.")}</p>
                ) : (
                  (step.author ? workflow.author_roles : workflow.review_roles).map((role) => (
                    <div key={role} className="form-check">
                      <input
                        id={`wf-role-${role}`}
                        type="checkbox"
                        className="form-check-input"
                        checked={step.roles.includes(role)}
                        onChange={(e) =>
                          setStep({ ...step, roles: e.target.checked ? [...step.roles, role] : step.roles.filter((r) => r !== role) })
                        }
                      />
                      <label className="form-check-label" htmlFor={`wf-role-${role}`}>{t(`role.${role}`)}</label>
                    </div>
                  ))
                )}
              </fieldset>
              <div className="col-12">
                <div className="form-check">
                  <input id="wf-comment" type="checkbox" className="form-check-input" disabled={mustExplain(step)} checked={step.comment || mustExplain(step)} onChange={(e) => setStep({ ...step, comment: e.target.checked })} />
                  <label className="form-check-label" htmlFor="wf-comment">{t("A comment is required")}</label>
                </div>
              </div>
            </div>
            <div className="d-flex justify-content-end gap-2 mt-3">
              <button type="button" className="btn btn-outline-secondary" onClick={() => setStep(null)}>{t("c.cancel")}</button>
              <button type="submit" className="btn btn-primary">{t("Apply")}</button>
            </div>
          </form>
        </Modal>
      )}

      {saving && (
        <Confirm title={t("Save the new workflow?")} action={t("Save changes")} busy={busy} error={error} onConfirm={() => send(false)} onClose={() => setSaving(false)}>
          <p>{t("It applies at once, also to proposals in progress.")}</p>
          <label className="form-label" htmlFor="wf-reason">{t("c.reason")}</label>
          <input id="wf-reason" className="form-control" maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
        </Confirm>
      )}
    </section>
  );
}
