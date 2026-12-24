"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { usePageName } from "@/lib/pageName";
import { recordPath } from "@/lib/recordPath";

interface Program {
  id: number;
  title: string;
  status_display: string;
}

interface Objective {
  id: number;
  title: string;
  programs: Program[];
}

interface Outcome {
  id: number;
  code: string;
  title: string;
  objectives: Objective[];
}

interface Goal {
  id: number;
  code: string;
  title: string;
  framework: string;
  framework_display: string;
  ministry_name: string;
  status_display: string;
  outcomes: Outcome[];
}

const has = (word: string, ...texts: string[]) => texts.some((s) => s.toLowerCase().includes(word));

/** The part of a goal that matches the word: a matching record keeps all that
 * is under it, and the records above a match stay to show where it belongs. */
function matching(goal: Goal, word: string): Goal | null {
  if (!word || has(word, goal.code, goal.title)) return goal;
  const outcomes = goal.outcomes.flatMap((o) => {
    if (has(word, o.code, o.title)) return [o];
    const objectives = o.objectives.flatMap((ob) => {
      if (has(word, ob.title)) return [ob];
      const programs = ob.programs.filter((p) => has(word, p.title));
      return programs.length ? [{ ...ob, programs }] : [];
    });
    return objectives.length ? [{ ...o, objectives }] : [];
  });
  return outcomes.length ? { ...goal, outcomes } : null;
}

const Nothing = ({ text }: { text: string }) => (
  <div className="text-secondary small fst-italic ms-3 mt-1 mb-3">{text}</div>
);

export default function ResultsChainPage() {
  const { t } = useI18n();
  usePageName(t("Results chain"));
  const [goals, setGoals] = useState<Goal[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [search, setSearch] = useState("");
  const [framework, setFramework] = useState("");
  const [ministry, setMinistry] = useState("");
  const [open, setOpen] = useState<Set<number>>(new Set());

  const load = useCallback(() => {
    setFailed(false);
    apiFetch<Goal[]>("/api/strategic-goals/results_chain/")
      .then((list) => {
        setGoals(list);
        if (list.length) setOpen(new Set([list[0].id]));
      })
      .catch(() => setFailed(true));
  }, []);
  useEffect(load, [load]);

  const word = search.trim().toLowerCase();
  const shown = useMemo(
    () =>
      (goals ?? [])
        .filter((g) => (!framework || g.framework === framework) && (!ministry || g.ministry_name === ministry))
        .flatMap((g) => matching(g, word) ?? []),
    [goals, framework, ministry, word],
  );
  const frameworks = [...new Map((goals ?? []).map((g) => [g.framework, g.framework_display]))];
  const ministries = [...new Set((goals ?? []).map((g) => g.ministry_name))].sort();
  // While searching, everything found is in view.
  const isOpen = (id: number) => Boolean(word) || open.has(id);
  const allOpen = shown.length > 0 && shown.every((g) => isOpen(g.id));

  function toggle(id: number, show: boolean) {
    if (word || open.has(id) === show) return;
    const next = new Set(open);
    if (show) next.add(id);
    else next.delete(id);
    setOpen(next);
  }

  return (
    <div>
      <div className="d-flex flex-wrap gap-2 align-items-center justify-content-between mb-2">
        <h1 className="h3 fw-semibold mb-0">{t("Results chain")}</h1>
        <Link href="/planning/strategy" className="btn btn-outline-secondary">
          <i className="bi bi-arrow-left me-1" aria-hidden /> {t("Back to Planning")}
        </Link>
      </div>
      <p className="text-secondary mb-3">
        {t("A hierarchical view mapping Strategic Goals down to specific Programs.")}
      </p>

      {failed ? (
        <LoadFailed onRetry={load} />
      ) : goals === null ? (
        <div className="text-secondary small">{t("common.loading")}</div>
      ) : goals.length === 0 ? (
        <div className="alert alert-info">{t("No strategic goals found.")}</div>
      ) : (
        <>
          <div className="row g-2 mb-3 align-items-end">
            <div className="col-12 col-md-4">
              <label className="form-label small mb-1" htmlFor="chain-search">{t("c.search")}</label>
              <input
                id="chain-search"
                type="search"
                className="form-control"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            <div className="col-6 col-md-3">
              <label className="form-label small mb-1" htmlFor="chain-framework">{t("c.framework")}</label>
              <select
                id="chain-framework"
                className="form-select"
                value={framework}
                onChange={(e) => setFramework(e.target.value)}
              >
                <option value="">{t("All frameworks")}</option>
                {frameworks.map(([code, name]) => <option key={code} value={code}>{t(name)}</option>)}
              </select>
            </div>
            <div className="col-6 col-md-3">
              <label className="form-label small mb-1" htmlFor="chain-ministry">{t("c.ministry")}</label>
              <select
                id="chain-ministry"
                className="form-select"
                value={ministry}
                onChange={(e) => setMinistry(e.target.value)}
              >
                <option value="">{t("c.allMinistries")}</option>
                {ministries.map((name) => <option key={name} value={name}>{name}</option>)}
              </select>
            </div>
            <div className="col-12 col-md-2">
              <button
                type="button"
                className="btn btn-outline-secondary w-100"
                disabled={Boolean(word) || shown.length === 0}
                onClick={() => setOpen(allOpen ? new Set() : new Set(shown.map((g) => g.id)))}
              >
                {allOpen ? t("Close all") : t("Open all")}
              </button>
            </div>
          </div>
          <p className="small text-secondary" role="status">
            {t("{n} of {total} goals", { n: shown.length, total: goals.length })}
          </p>

          <div className="d-flex flex-column gap-3">
            {shown.map((goal) => (
              <details
                key={goal.id}
                className="goal-chain"
                open={isOpen(goal.id)}
                onToggle={(e) => toggle(goal.id, e.currentTarget.open)}
              >
                <summary className="card border-primary border-start border-4 mb-0 shadow-sm">
                  <div className="card-body d-flex gap-3">
                    <i className="bi bi-chevron-right align-self-center" aria-hidden />
                    <div>
                      <span className="badge bg-primary-subtle text-primary-emphasis mb-2">{t("Strategic Goal")}</span>
                      <h2 className="h5 fw-bold mb-1">
                        {goal.code && <span className="me-2 text-primary">{goal.code}</span>}
                        {goal.title}
                      </h2>
                      <div className="small text-secondary">
                        {t(goal.framework_display)} · {goal.ministry_name} · {t(goal.status_display)}
                      </div>
                    </div>
                  </div>
                </summary>

                <div className="ps-3 ps-md-4 ms-2 ms-md-3 pt-3 border-start border-2 border-primary-subtle">
                  <Link href={recordPath("/planning/goals", goal.id, goal.title)} className="small d-inline-block mb-3">
                    {t("Open the goal")}
                  </Link>
                  {goal.outcomes.map((outcome) => (
                    <div key={outcome.id} className="mb-4">
                      <div className="card border-success border-start border-3 mb-3 shadow-sm">
                        <div className="card-body py-3">
                          <span className="badge bg-success-subtle text-success-emphasis mb-1">{t("Outcome")}</span>
                          <h3 className="h6 fw-semibold mb-1">
                            {outcome.code && <span className="me-2 text-success">{outcome.code}</span>}
                            {outcome.title}
                          </h3>
                        </div>
                      </div>

                      <div className="ps-3 ps-md-4 ms-2 ms-md-3 border-start border-2 border-success-subtle">
                        {outcome.objectives.map((obj) => (
                          <div key={obj.id} className="mb-3">
                            <div className="card border-warning border-start border-3 mb-2 shadow-sm">
                              <div className="card-body py-2">
                                <span className="badge bg-warning-subtle text-warning-emphasis mb-1">{t("Objective")}</span>
                                <h4 className="h6 fw-medium mb-0">{obj.title}</h4>
                              </div>
                            </div>

                            <div className="ps-3 ps-md-4 ms-2 ms-md-3 border-start border-2 border-warning-subtle">
                              {obj.programs.map((prog) => (
                                <div key={prog.id} className="card border-0 bg-light mb-2">
                                  <div className="card-body py-2 px-3 d-flex flex-wrap gap-2 justify-content-between align-items-center">
                                    <span>
                                      <i className="bi bi-gear-fill text-secondary me-2" aria-hidden />
                                      {prog.title}
                                    </span>
                                    <span className="badge bg-white text-dark border">{t(prog.status_display)}</span>
                                  </div>
                                </div>
                              ))}
                              {obj.programs.length === 0 && <Nothing text={t("No programs defined.")} />}
                            </div>
                          </div>
                        ))}
                        {outcome.objectives.length === 0 && <Nothing text={t("No objectives defined.")} />}
                      </div>
                    </div>
                  ))}
                  {goal.outcomes.length === 0 && <Nothing text={t("No outcomes defined.")} />}
                </div>
              </details>
            ))}
            {shown.length === 0 && (
              <div className="alert alert-info mb-0">{t("Nothing matches your search.")}</div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
