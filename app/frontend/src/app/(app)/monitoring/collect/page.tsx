"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, apiFetch, downloadFile, type User } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  cacheIndicators,
  getCachedIndicators,
  queue,
  type CachedIndicator,
  type QueuedRecord,
} from "@/lib/offlineQueue";
import { useI18n } from "@/lib/i18n";
import { CategoryField, useDimensions } from "@/components/CategoryField";
import { useCan } from "@/lib/permissions";
import { withLock } from "@/lib/withLock";

interface SyncResult {
  client_uuid?: string;
  status: "created" | "duplicate" | "error";
  errors?: Record<string, unknown>;
}

/** The server's reasons as plain sentences. */
function reasons(errors: Record<string, unknown> | undefined): string {
  return Object.values(errors ?? {})
    .flat()
    .map(String)
    .join(" ");
}

type Note = { kind: "success" | "info" | "warning"; text: string };

/** Records sent in one request; the server accepts at most 500. */
const BATCH = 200;

export default function CollectPage() {
  const { can } = useCan();
  const canEnter = can("indicator_value", "create");
  const { t } = useI18n();
  const dimensions = useDimensions();
  const { user, offline } = useAuth();
  const userId = user?.id;
  // An account limited to a municipality records only that municipality's values.
  const region = user?.region_code ?? "";
  const [connected, setConnected] = useState(true);
  const online = connected && !offline;
  const [indicators, setIndicators] = useState<CachedIndicator[]>([]);
  const [items, setItems] = useState<QueuedRecord[]>([]);
  const [syncing, setSyncing] = useState(false);
  const [others, setOthers] = useState(0);
  const [loaded, setLoaded] = useState(false);
  const [notes, setNotes] = useState<Note[]>([]);

  const [indicatorId, setIndicatorId] = useState<number | "">("");
  const [year, setYear] = useState(() => String(new Date().getFullYear()));
  const [quarter, setQuarter] = useState("");
  const [dimension, setDimension] = useState(region && "municipality");
  const [category, setCategory] = useState(region);
  const [value, setValue] = useState("");

  // Changing the language must not send again, so the effects read t from here.
  const tRef = useRef(t);
  tRef.current = t;

  const refresh = useCallback(async () => {
    if (userId === undefined) return;
    setItems(await queue.list(userId));
    setOthers(await queue.countOthers(userId));
  }, [userId]);

  const loadIndicators = useCallback(async () => {
    try {
      const data = await apiFetch<CachedIndicator[]>("/api/me-progress/");
      const slim = data.map((d) => ({
        id: d.id,
        code: d.code,
        name: d.name,
        unit: d.unit,
        disaggregations: d.disaggregations,
      }));
      setIndicators(slim);
      await cacheIndicators(slim);
    } catch {
      setIndicators(await getCachedIndicators());
    }
  }, []);

  const sync = useCallback(async () => {
    if (userId === undefined) return;
    const say = tRef.current;
    // One tab at a time; the next one finds the queue already empty.
    await withLock("spimis-sync", async () => {
      const pending = await queue.list(userId);
      if (pending.length === 0) return;
      setSyncing(true);
      setNotes([]);
      try {
        // Another tab may have signed in as someone else since this page opened.
        const me = await apiFetch<User>("/api/auth/me/");
        if (me.id !== userId) {
          setNotes([{ kind: "warning", text: say("collect.otherAccount") }]);
          return;
        }
        const results: SyncResult[] = [];
        for (let i = 0; i < pending.length; i += BATCH) {
          const res = await apiFetch<{ results: SyncResult[] }>("/api/data-collection/sync/", {
            method: "POST",
            body: JSON.stringify({
              records: pending.slice(i, i + BATCH).map((r) => ({
                client_uuid: r.client_uuid,
                indicator: r.indicator,
                period_year: r.period_year,
                period_quarter: r.period_quarter,
                dimension: r.dimension,
                category: r.category,
                value: r.value,
              })),
            }),
          });
          results.push(...res.results);
        }
        let sent = 0;
        let refused = 0;
        for (const result of results) {
          if (!result.client_uuid) continue;
          if (result.status === "error") {
            refused++;
            await queue.update(result.client_uuid, {
              status: "error",
              error: reasons(result.errors),
            });
          } else {
            sent++;
            await queue.remove(result.client_uuid);
          }
        }
        const done: Note[] = [];
        if (sent) done.push({ kind: "success", text: say("collect.sent", { n: sent }) });
        if (refused) done.push({ kind: "warning", text: say("collect.refused", { n: refused }) });
        setNotes(done);
      } catch (err) {
        const key = !(err instanceof ApiError)
          ? "collect.noConnection"
          : err.status === 401
            ? "collect.signInAgain"
            : "collect.serverError";
        setNotes([{ kind: "warning", text: say(key) }]);
      } finally {
        setSyncing(false);
        await refresh();
      }
    });
  }, [refresh, userId]);

  useEffect(() => {
    const update = () => setConnected(navigator.onLine);
    update();
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);

  useEffect(() => {
    refresh();
    getCachedIndicators()
      .then((cached) => setIndicators((now) => (now.length ? now : cached)))
      .finally(() => setLoaded(true));
  }, [refresh]);

  // On opening with a connection, and each time the connection returns.
  useEffect(() => {
    if (!online || !navigator.onLine) return;
    loadIndicators();
    sync();
  }, [online, loadIndicators, sync]);

  async function onAdd(e: React.FormEvent) {
    e.preventDefault();
    if (indicatorId === "" || userId === undefined) return;
    const indicator = indicators.find((i) => i.id === indicatorId);
    try {
      await queue.add(userId, {
        indicator: indicatorId,
        indicator_code: indicator?.code || String(indicatorId),
        period_year: Number(year),
        period_quarter: quarter ? Number(quarter) : null,
        dimension,
        category,
        value,
      });
    } catch {
      setNotes([{ kind: "warning", text: t("collect.saveFailed") }]);
      return;
    }
    setNotes([]);
    setValue("");
    setQuarter("");
    setDimension(region && "municipality");
    setCategory(region);
    await refresh();
  }

  const selected = indicators.find((i) => i.id === indicatorId);

  return (
    <div>
      <div className="d-flex flex-wrap gap-2 align-items-center justify-content-between mb-3">
        <h1 className="h3 fw-semibold mb-0">{t("collect.title")}</h1>
        <span className={`badge ${online ? "bg-success" : "bg-secondary"}`}>
          {online ? t("collect.online") : t("collect.offline")}
        </span>
      </div>

      <div aria-live="polite">
        {notes.map((n) => (
          <div key={n.text} className={`alert alert-${n.kind} py-2 small`}>
            {n.text}
          </div>
        ))}
      </div>
      {others > 0 && (
        <div className="alert alert-info py-2 small">{t("collect.othersWaiting", { n: others })}</div>
      )}
      {canEnter && !online && loaded && indicators.length === 0 && (
        <div className="alert alert-warning py-2 small">{t("collect.noIndicators")}</div>
      )}

      {canEnter ? (
        <form onSubmit={onAdd} className="card mb-4">
          <div className="card-body">
            <div className="row g-3 align-items-end">
              <div className="col-12 col-md-4">
                <label htmlFor="src-indicator" className="form-label">{t("collect.indicator")}</label>
                <select id="src-indicator"
                  value={indicatorId}
                  onChange={(e) => {
                    setIndicatorId(e.target.value ? Number(e.target.value) : "");
                    setDimension("");
                    setCategory("");
                  }}
                  className="form-select"
                  required
                >
                  <option value="">—</option>
                  {indicators.map((i) => (
                    <option key={i.id} value={i.id}>
                      {i.code} — {i.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-6 col-md-2">
                <label htmlFor="src-year" className="form-label">{t("me.field.year")}</label>
                <input id="src-year"
                  type="number"
                  required
                  value={year}
                  onChange={(e) => setYear(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-6 col-md-2">
                <label htmlFor="src-quarter" className="form-label">{t("me.field.quarter")}</label>
                <select id="src-quarter"
                  value={quarter}
                  onChange={(e) => setQuarter(e.target.value)}
                  className="form-select"
                >
                  <option value="">—</option>
                  <option value="1">Q1</option>
                  <option value="2">Q2</option>
                  <option value="3">Q3</option>
                  <option value="4">Q4</option>
                </select>
              </div>
              <div className="col-6 col-md-2">
                <label htmlFor="src-dimension" className="form-label">{t("me.field.dimension")}</label>
                <select id="src-dimension"
                  value={dimension}
 disabled={Boolean(region)}
                  onChange={(e) => {
                    setDimension(e.target.value);
                    setCategory("");
                  }}
                  className="form-select"
                >
                  <option value="">{t("collect.total")}</option>
                  {(region ? ["municipality"] : selected?.disaggregations || []).map((d) => (
                    <option key={d} value={d}>
                      {t(dimensions.find((x) => x.code === d)?.label ?? d)}
                    </option>
                  ))}
                </select>
              </div>
              {dimension && (
                <div className="col-6 col-md-2">
                  <label className="form-label" htmlFor="value-category">{t("me.field.category")}</label>
                  <CategoryField
                    id="value-category"
                    dimensions={dimensions}
                    dimension={dimension}
                    value={category}
                    onChange={setCategory}
 disabled={Boolean(region)}
                  />
                </div>
              )}
              <div className="col-6 col-md-2">
                <label htmlFor="src-value" className="form-label">{t("me.field.value")}</label>
                <input id="src-value"
                  type="number"
                  step="any"
                  required
                  value={value}
                  onChange={(e) => setValue(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-12">
                <button type="submit" className="btn btn-primary">
                  {t("collect.add")}
                </button>
              </div>
            </div>
          </div>
        </form>
      ) : (
        <div className="alert alert-secondary small">
          <i className="bi bi-info-circle me-2" />
          {t("collect.viewOnly")}
        </div>
      )}

      <div className="d-flex align-items-center justify-content-between mb-2">
        <h2 className="h5 mb-0">
          {t("collect.queue")} <span className="badge bg-secondary">{items.length}</span>
        </h2>
        <div className="d-flex gap-2">
          <button
            type="button"
            className="btn btn-outline-secondary"
            disabled={!online}
            onClick={() =>
              downloadFile("/api/data-collection/template/", "indicator_values_template.xlsx").catch(
                () => setNotes([{ kind: "warning", text: t("collect.templateFailed") }]),
              )
            }
          >
            <i className="bi bi-download me-1" /> {t("collect.template")}
          </button>
          <button
            className="btn btn-outline-primary"
            onClick={sync}
            disabled={syncing || !online || items.length === 0}
          >
            {syncing ? t("collect.syncing") : t("collect.sync")}
          </button>
        </div>
      </div>

      <div className="card">
        {items.length === 0 ? (
          <div className="card-body text-secondary small">{t("collect.empty")}</div>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle mb-0">
              <thead className="table-light">
                <tr>
                  <th>{t("collect.indicator")}</th>
                  <th>{t("me.field.year")}</th>
                  <th>{t("me.field.dimension")}</th>
                  <th>{t("me.field.value")}</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {items.map((r) => (
                  <tr key={r.client_uuid}>
                    <td className="fw-medium">{r.indicator_code}</td>
                    <td className="text-secondary">
                      {r.period_year}
                      {r.period_quarter ? ` Q${r.period_quarter}` : ""}
                    </td>
                    <td className="text-secondary">
                      {r.dimension ? `${r.dimension}: ${r.category}` : t("collect.total")}
                    </td>
                    <td className="text-secondary">{r.value}</td>
                    <td>
                      {r.status === "error" ? (
                        <>
                          <span className="badge bg-danger">{t("collect.error")}</span>
                          <div className="small text-danger mt-1">{r.error}</div>
                        </>
                      ) : (
                        <span className="badge bg-warning text-dark">{t("collect.pending")}</span>
                      )}
                      <button
                        type="button"
                        className="btn btn-sm btn-link text-danger"
                        aria-label={t("collect.remove")}
                        onClick={async () => {
                          await queue.remove(r.client_uuid);
                          await refresh();
                        }}
                      >
                        ✕
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
