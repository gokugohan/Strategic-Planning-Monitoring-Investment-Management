"use client";

import { useEffect, useState } from "react";

import { Confirm } from "@/components/Modal";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";

interface Health {
  ok: boolean;
  checked_at: string;
  checks: Record<string, { ok: boolean; detail: string }>;
  last_good_backup: string | null;
}
interface SeedStatus {
  is_seeded: boolean;
  demo_tools_enabled: boolean;
  counts: Record<string, number>;
}

const CHECKS: Record<string, [label: string, use: string]> = {
  database: ["Database", "Keeps all records."],
  redis: ["Redis", "Sign-in limits and the queue of background work."],
  storage: ["Document storage", "Keeps uploaded files."],
  worker: ["Background work", "Sends e-mails, reminders and backups."],
  migrations: ["Database version", "The database fits the installed program."],
  email: ["E-mail", "Notifications by e-mail."],
  backups: ["Backups", "A verified backup from the last days."],
};

const COUNTS: Record<string, string> = {
  users: "Users",
  strategic_goals: "Goals",
  outcomes: "Outcomes",
  objectives: "Objectives",
  programs: "Programmes",
  proposals: "Proposals",
  indicators: "Indicators",
  indicator_values: "Indicator values",
  budget_ceilings: "Budget ceilings",
  budget_allocations: "Budget allocations",
};

const time = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", { dateStyle: "short", timeStyle: "short" });

export default function SystemHealthPage() {
  const { t } = useI18n();
  const [health, setHealth] = useState<Health | null>(null);
  const [seed, setSeed] = useState<SeedStatus | null>(null);
  const [failed, setFailed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [purging, setPurging] = useState(false);
  const [error, setError] = useState("");

  async function check() {
    setLoading(true);
    setFailed(false);
    try {
      setHealth(await apiFetch<Health>("/api/admin/health/"));
      setSeed(await apiFetch<SeedStatus>("/api/admin/seed-demo/"));
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    check();
  }, []);

  async function demo(action: "seed" | "purge") {
    setBusy(true);
    setError("");
    try {
      const result = await apiFetch<{ status: SeedStatus }>(`/api/admin/seed-demo/${action}/`, {
        method: "POST",
        body: "{}",
      });
      setSeed(result.status);
      setPurging(false);
    } catch (e) {
      setError(errorText(e, t("c.failed")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="d-flex flex-wrap align-items-start justify-content-between gap-2 mb-3">
        <div>
          <h1 className="h3 mb-1">{t("System health")}</h1>
          <p className="text-secondary mb-0">
            {health ? t("Checked {time}", { time: time(health.checked_at) }) : t("c.loading")}
          </p>
        </div>
        <button type="button" className="btn btn-outline-secondary" disabled={loading} onClick={check}>
          {t("Check again")}
        </button>
      </div>

      {failed && <div className="alert alert-danger" role="alert">{t("c.loadFailed")}</div>}
      {health && (
        <>
          <div className={`alert ${health.ok ? "alert-success" : "alert-warning"}`} role="status">
            {t(health.ok ? "Everything works." : "Some parts need attention.")}
          </div>
          <div className="card mb-4">
            <ul className="list-group list-group-flush">
              {Object.entries(health.checks).map(([name, result]) => {
                const [label, use] = CHECKS[name] ?? [name, ""];
                return (
                  <li key={name} className="list-group-item d-flex justify-content-between gap-3">
                    <div>
                      <div className="fw-medium">{t(label)}</div>
                      <div className="small text-secondary">{t(use)}</div>
                      {name === "backups" && (
                        <div className="small">
                          {t("Last good backup")}: {health.last_good_backup ? time(health.last_good_backup) : "—"}
                        </div>
                      )}
                      {!result.ok && result.detail && <div className="small text-danger">{t(result.detail)}</div>}
                    </div>
                    <span className={`badge align-self-start ${result.ok ? "badge-soft-success" : "badge-soft-danger"}`}>
                      {t(result.ok ? "Works" : "Problem")}
                    </span>
                  </li>
                );
              })}
            </ul>
          </div>
        </>
      )}

      {seed && (
        <div className="card mb-4">
          <div className="card-body">
            <h2 className="h5">{t("Records in the system")}</h2>
            <dl className="row row-cols-2 row-cols-md-5 g-3 mb-0">
              {Object.entries(seed.counts).map(([name, n]) => (
                <div key={name} className="col">
                  <dt className="small fw-normal text-secondary">{t(COUNTS[name] ?? name)}</dt>
                  <dd className="h5 mb-0">{n.toLocaleString("en-GB")}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      )}

      {seed?.demo_tools_enabled && (
        <div className="card">
          <div className="card-body">
            <h2 className="h5">{t("Demonstration data")}</h2>
            <p className="text-secondary">
              {t("Only on development and training systems. Example goals, programmes, proposals, indicators and budgets.")}
            </p>
            {error && !purging && <div className="alert alert-danger" role="alert">{error}</div>}
            <button
              type="button"
              className="btn btn-outline-secondary me-2"
              disabled={seed.is_seeded || busy}
              onClick={() => demo("seed")}
            >
              {t("Load the example data")}
            </button>
            <button
              type="button"
              className="btn btn-outline-danger"
              disabled={!seed.is_seeded || busy}
              onClick={() => {
                setError("");
                setPurging(true);
              }}
            >
              {t("Delete all planning data")}
            </button>
          </div>
        </div>
      )}
      {purging && (
        <Confirm
          title={t("Delete all planning data?")}
          action={t("Delete all planning data")}
          danger
          busy={busy}
          error={error}
          onConfirm={() => demo("purge")}
          onClose={() => setPurging(false)}
        >
          <p className="mb-0">
            {t("All goals, programmes, proposals, budgets, indicators and values are deleted for good. Users and reference data stay.")}
          </p>
        </Confirm>
      )}
    </div>
  );
}
