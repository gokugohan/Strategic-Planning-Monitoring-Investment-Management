"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

interface Program {
  id: number;
  title: string;
  status_display: string;
}

interface Objective {
  id: number;
  title: string;
  status_display: string;
  programs: Program[];
}

interface Outcome {
  id: number;
  code: string;
  title: string;
  status_display: string;
  objectives: Objective[];
}

interface StrategicGoal {
  id: number;
  code: string;
  title: string;
  status_display: string;
  outcomes: Outcome[];
}

export default function ResultsChainPage() {
  const { t } = useI18n();
  const [goals, setGoals] = useState<StrategicGoal[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<StrategicGoal[]>("/api/strategic-goals/results_chain/")
      .then(setGoals)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <div className="d-flex align-items-center justify-content-between mb-4">
        <h1 className="h3 fw-semibold mb-0">{t("Results chain")}</h1>
        <Link href="/planning/strategy" className="btn btn-outline-secondary">
          <i className="bi bi-arrow-left me-1" /> {t("Back to Planning")}
        </Link>
      </div>

      <div className="card mb-4 border-0 bg-transparent shadow-none">
        <div className="card-body p-0">
          <p className="text-secondary mb-4">
            {t("A hierarchical view mapping Strategic Goals down to specific Programs.")}
          </p>

          {loading ? (
            <div className="text-secondary small">{t("common.loading")}</div>
          ) : goals.length === 0 ? (
            <div className="alert alert-info">{t("No strategic goals found.")}</div>
          ) : (
            <div className="d-flex flex-column gap-5">
              {goals.map((goal) => (
                <div key={goal.id} className="results-chain-goal">
                  {/* Goal Level */}
                  <div className="card border-primary border-start border-4 mb-4 shadow-sm">
                    <div className="card-body">
                      <span className="badge bg-primary-subtle text-primary-emphasis mb-2">{t("Strategic Goal")}</span>
                      <h4 className="h5 fw-bold mb-1">
                        {goal.code && <span className="me-2 text-primary">{goal.code}</span>}
                        {goal.title}
                      </h4>
                      <span className="badge bg-light text-dark border">{t(goal.status_display)}</span>
                    </div>
                  </div>

                  {/* Outcomes Level */}
                  <div className="ps-4 ms-3 border-start border-2 border-primary-subtle">
                    {goal.outcomes.map((outcome) => (
                      <div key={outcome.id} className="mb-4">
                        <div className="card border-success border-start border-3 mb-3 shadow-sm">
                          <div className="card-body py-3">
                            <span className="badge bg-success-subtle text-success-emphasis mb-1">{t("Outcome")}</span>
                            <h5 className="h6 fw-semibold mb-1">
                              {outcome.code && <span className="me-2 text-success">{outcome.code}</span>}
                              {outcome.title}
                            </h5>
                          </div>
                        </div>

                        {/* Objectives Level */}
                        <div className="ps-4 ms-3 border-start border-2 border-success-subtle">
                          {outcome.objectives.map((obj) => (
                            <div key={obj.id} className="mb-3">
                              <div className="card border-warning border-start border-3 mb-2 shadow-sm">
                                <div className="card-body py-2">
                                  <span className="badge bg-warning-subtle text-warning-emphasis mb-1">{t("Objective")}</span>
                                  <h6 className="fw-medium mb-0">{obj.title}</h6>
                                </div>
                              </div>

                              {/* Programs Level */}
                              <div className="ps-4 ms-3 border-start border-2 border-warning-subtle">
                                {obj.programs.map((prog) => (
                                  <div key={prog.id} className="card border-0 bg-light mb-2">
                                    <div className="card-body py-2 px-3 d-flex justify-content-between align-items-center">
                                      <span>
                                        <i className="bi bi-gear-fill text-secondary me-2"></i>
                                        {prog.title}
                                      </span>
                                      <span className="badge bg-white text-dark border">{t(prog.status_display)}</span>
                                    </div>
                                  </div>
                                ))}
                                {obj.programs.length === 0 && (
                                  <div className="text-secondary small fst-italic ms-3 mt-1">{t("No programs defined.")}</div>
                                )}
                              </div>
                            </div>
                          ))}
                          {outcome.objectives.length === 0 && (
                            <div className="text-secondary small fst-italic ms-3 mt-1 mb-3">{t("No objectives defined.")}</div>
                          )}
                        </div>
                      </div>
                    ))}
                    {goal.outcomes.length === 0 && (
                      <div className="text-secondary small fst-italic ms-3 mt-2">{t("No outcomes defined.")}</div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
