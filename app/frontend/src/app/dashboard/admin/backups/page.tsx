"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

type Backup = {
  id: number;
  name: string;
  trigger: "scheduled" | "manual";
  status: "running" | "succeeded" | "failed" | "expired";
  requested_by_name: string;
  started_at: string;
  finished_at: string | null;
  database_bytes: number;
  document_count: number;
  documents_bytes: number;
  documents_copied: number;
  error: string;
  verified_at: string | null;
  verify_ok: boolean | null;
  verify_detail: string;
};

type Overview = {
  health: {
    ok: boolean;
    last_good_at: string | null;
    max_age_hours: number;
    running: boolean;
    disk: { free_bytes: number; total_bytes: number } | null;
  };
  policy: { schedule: string; keep_daily: number; keep_weekly: number; keep_monthly: number; location: string };
  results: Backup[];
};

// Status colours are always paired with an icon and a label.
const STATE = {
  good: { icon: "bi-check-circle-fill", color: "#0aac23" },
  warning: { icon: "bi-exclamation-triangle-fill", color: "#fbb315" },
  critical: { icon: "bi-x-octagon-fill", color: "#dc3c3d" },
  neutral: { icon: "bi-hourglass-split", color: "var(--bs-secondary-color)" },
  muted: { icon: "bi-archive", color: "var(--bs-secondary-color)" },
};

function stateOf(b: Backup): { kind: keyof typeof STATE; label: string } {
  if (b.status === "running") return { kind: "neutral", label: "Running" };
  if (b.status === "failed") return { kind: "critical", label: "Failed" };
  if (b.status === "expired") return { kind: "muted", label: "Expired" };
  if (b.verify_ok === false) return { kind: "critical", label: "Failed check" };
  if (b.verify_ok) return { kind: "good", label: "Verified" };
  return { kind: "warning", label: "Not verified" };
}

function Status({ kind, label }: { kind: keyof typeof STATE; label: string }) {
  const s = STATE[kind];
  return (
    <span className="text-nowrap">
      <i className={`bi ${s.icon} me-1`} style={{ color: s.color }} aria-hidden="true" />
      {label}
    </span>
  );
}

function size(bytes: number) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / 1024 ** i).toFixed(i ? 1 : 0)} ${units[i]}`;
}

const when = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—";

function ago(iso: string) {
  const hours = (Date.now() - new Date(iso).getTime()) / 3_600_000;
  if (hours < 1) return "less than an hour ago";
  if (hours < 48) return `${Math.round(hours)} hours ago`;
  return `${Math.round(hours / 24)} days ago`;
}

export default function BackupsPage() {
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [showExpired, setShowExpired] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await apiFetch<Overview>("/api/admin/backups/"));
      setError("");
    } catch {
      setError("Could not load backups. Only system administrators can see this page.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // Follow a run in progress.
  const running = data?.health.running;
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(load, 4000);
    return () => clearInterval(timer);
  }, [running, load]);

  async function post(path: string, message: string) {
    setBusy(true);
    setNotice("");
    setError("");
    try {
      await apiFetch(path, { method: "POST" });
      setNotice(message);
      await load();
      setTimeout(load, 1500);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The request failed.");
    } finally {
      setBusy(false);
    }
  }

  const health = data?.health;
  const rows = (data?.results || []).filter((b) => showExpired || b.status !== "expired");
  const latest = data?.results.find((b) => b.status !== "expired");

  return (
    <div>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-4">
        <div>
          <h1 className="h3 fw-semibold mb-1">Backups</h1>
          <p className="text-body-secondary mb-0 small">
            Database and documents, backed up automatically and checked after every run.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          disabled={busy || !!health?.running}
          onClick={() => post("/api/admin/backups/run/", "Backup started. This page updates when it finishes.")}
        >
          <i className="bi bi-cloud-arrow-up me-2" aria-hidden="true" />
          {health?.running ? "Backup running…" : "Back up now"}
        </button>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {notice && <div className="alert alert-info">{notice}</div>}

      {data && health && (
        <div className="row g-3 mb-4">
          <div className="col-md-4">
            <div className="card h-100">
              <div className="card-body">
                <div className="small text-body-secondary mb-1">Protection</div>
                <div className="h5 mb-1">
                  {health.ok ? (
                    <Status kind="good" label="Up to date" />
                  ) : (
                    <Status kind="critical" label="Needs attention" />
                  )}
                </div>
                <div className="small text-body-secondary">
                  {health.last_good_at
                    ? `Last verified backup ${ago(health.last_good_at)}.`
                    : "No verified backup yet."}
                  {!health.ok && ` Expected at least every ${health.max_age_hours} hours.`}
                </div>
              </div>
            </div>
          </div>
          <div className="col-md-4">
            <div className="card h-100">
              <div className="card-body">
                <div className="small text-body-secondary mb-1">Latest backup</div>
                <div className="h5 mb-1">{latest ? <Status {...stateOf(latest)} /> : "—"}</div>
                <div className="small text-body-secondary">
                  {latest
                    ? `${when(latest.started_at)} · database ${size(latest.database_bytes)} · ${latest.document_count} documents`
                    : "None yet."}
                </div>
              </div>
            </div>
          </div>
          <div className="col-md-4">
            <div className="card h-100">
              <div className="card-body">
                <div className="small text-body-secondary mb-1">Backup storage</div>
                <div className="h5 mb-1">{health.disk ? `${size(health.disk.free_bytes)} free` : "Unavailable"}</div>
                <div className="small text-body-secondary">
                  {health.disk ? `of ${size(health.disk.total_bytes)} · ` : ""}
                  <code className="small text-body">{data.policy.location}</code>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="card mb-4">
        <div className="card-header bg-transparent d-flex flex-wrap align-items-center justify-content-between gap-2">
          <h2 className="h6 mb-0">History</h2>
          <div className="form-check form-switch mb-0 small">
            <input
              id="show-expired"
              className="form-check-input"
              type="checkbox"
              checked={showExpired}
              onChange={(e) => setShowExpired(e.target.checked)}
            />
            <label className="form-check-label" htmlFor="show-expired">
              Show expired
            </label>
          </div>
        </div>
        <div className="table-responsive">
          <table className="table align-middle mb-0">
            <thead>
              <tr>
                <th>Backup</th>
                <th>Status</th>
                <th className="text-end">Database</th>
                <th className="text-end">Documents</th>
                <th>Check</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {!data ? (
                <tr>
                  <td colSpan={6} className="text-center py-4">
                    <div className="spinner-border spinner-border-sm" role="status" aria-label="Loading" />
                  </td>
                </tr>
              ) : rows.length === 0 ? (
                <tr>
                  <td colSpan={6} className="text-center text-body-secondary py-4">
                    No backups yet. The first one runs tonight, or use “Back up now”.
                  </td>
                </tr>
              ) : (
                rows.map((b) => (
                  <tr key={b.id}>
                    <td>
                      <div className="fw-medium">{when(b.started_at)}</div>
                      <div className="small text-body-secondary">
                        <span className="font-monospace">{b.name}</span> ·{" "}
                        {b.trigger === "manual" ? `manual${b.requested_by_name ? `, ${b.requested_by_name}` : ""}` : "scheduled"}
                      </div>
                    </td>
                    <td>
                      <Status {...stateOf(b)} />
                      {b.error && <div className="small text-body-secondary text-break">{b.error}</div>}
                    </td>
                    <td className="text-end text-nowrap">{b.status === "succeeded" ? size(b.database_bytes) : "—"}</td>
                    <td className="text-end text-nowrap">
                      {b.status === "succeeded" ? (
                        <>
                          {b.document_count} · {size(b.documents_bytes)}
                          {b.documents_copied > 0 && (
                            <div className="small text-body-secondary">{b.documents_copied} new</div>
                          )}
                        </>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="small text-body-secondary" style={{ maxWidth: 320 }}>
                      {b.verified_at ? (
                        <>
                          {b.verify_detail}
                          <div>Checked {when(b.verified_at)}</div>
                        </>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="text-end">
                      {b.status === "succeeded" && (
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-secondary text-nowrap"
                          disabled={busy}
                          onClick={() => post(`/api/admin/backups/${b.id}/verify/`, `Checking ${b.name}…`)}
                        >
                          Check again
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {data && (
        <div className="row g-3">
          <div className="col-lg-6">
            <div className="card h-100">
              <div className="card-header bg-transparent">
                <h2 className="h6 mb-0">Policy</h2>
              </div>
              <div className="card-body small">
                <dl className="row mb-0">
                  <dt className="col-sm-4 fw-normal text-body-secondary">Schedule</dt>
                  <dd className="col-sm-8">{data.policy.schedule}</dd>
                  <dt className="col-sm-4 fw-normal text-body-secondary">Kept</dt>
                  <dd className="col-sm-8">
                    Every backup from the last 24 hours, then the newest of each of the last {data.policy.keep_daily}{" "}
                    days, {data.policy.keep_weekly} weeks and {data.policy.keep_monthly} months.
                  </dd>
                  <dt className="col-sm-4 fw-normal text-body-secondary">Each run</dt>
                  <dd className="col-sm-8 mb-0">
                    Full database dump plus any new documents, a checksum, and a read-back check. Administrators are
                    notified by e-mail if a run fails.
                  </dd>
                </dl>
              </div>
            </div>
          </div>
          <div className="col-lg-6">
            <div className="card h-100">
              <div className="card-header bg-transparent">
                <h2 className="h6 mb-0">Recovery</h2>
              </div>
              <div className="card-body small">
                <p className="mb-2">
                  Restoring replaces live data, so it is done from the server by the system administrator, not from this
                  page.
                </p>
                <ol className="ps-3 mb-0">
                  <li className="mb-1">
                    Practise first:{" "}
                    <code className="text-body">docker compose run --rm backend python manage.py restore_backup NAME --into spimis_drill --create</code>{" "}
                    restores into a separate database and leaves live data alone.
                  </li>
                  <li className="mb-1">
                    To recover: <code className="text-body">docker compose stop backend worker beat</code>, then{" "}
                    <code className="text-body">docker compose run --rm backend python manage.py restore_backup NAME --yes</code>, then start
                    the services again.
                  </li>
                  <li>
                    <code className="text-body">restore_backup --list</code> shows every backup on disk and whether it is intact.
                  </li>
                </ol>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
