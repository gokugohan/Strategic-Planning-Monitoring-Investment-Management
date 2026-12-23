"use client";

import { useCallback, useEffect, useState } from "react";

import { apiFetch, downloadFile } from "@/lib/api";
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

interface SyncResult {
  client_uuid?: string;
  status: "created" | "duplicate" | "error";
  errors?: Record<string, unknown>;
}

export default function CollectPage() {
  const { can } = useCan();
  const canEnter = can("indicator_value", "create");
  const { t } = useI18n();
  const dimensions = useDimensions();
  const [online, setOnline] = useState(true);
  const [indicators, setIndicators] = useState<CachedIndicator[]>([]);
  const [items, setItems] = useState<QueuedRecord[]>([]);
  const [syncing, setSyncing] = useState(false);
  const [message, setMessage] = useState("");

  const [indicatorId, setIndicatorId] = useState<number | "">("");
  const [year, setYear] = useState("2025");
  const [quarter, setQuarter] = useState("");
  const [dimension, setDimension] = useState("");
  const [category, setCategory] = useState("");
  const [value, setValue] = useState("");

  const refresh = useCallback(async () => setItems(await queue.list()), []);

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
    const pending = await queue.list();
    if (pending.length === 0) return;
    setSyncing(true);
    setMessage("");
    try {
      const payload = {
        records: pending.map((r) => ({
          client_uuid: r.client_uuid,
          indicator: r.indicator,
          period_year: r.period_year,
          period_quarter: r.period_quarter,
          dimension: r.dimension,
          category: r.category,
          value: r.value,
        })),
      };
      const res = await apiFetch<{ results: SyncResult[] }>("/api/data-collection/sync/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      for (const result of res.results) {
        if (!result.client_uuid) continue;
        if (result.status === "created" || result.status === "duplicate") {
          await queue.remove(result.client_uuid);
        } else {
          await queue.update(result.client_uuid, {
            status: "error",
            error: JSON.stringify(result.errors),
          });
        }
      }
      await refresh();
      setMessage("Sync complete.");
    } catch {
      setMessage("Still offline — records remain queued.");
    } finally {
      setSyncing(false);
    }
  }, [refresh]);

  useEffect(() => {
    setOnline(navigator.onLine);
    refresh();
    getCachedIndicators().then(setIndicators);
    if (navigator.onLine) loadIndicators();

    const goOnline = () => {
      setOnline(true);
      loadIndicators();
      sync();
    };
    const goOffline = () => setOnline(false);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, [loadIndicators, refresh, sync]);

  async function onAdd(e: React.FormEvent) {
    e.preventDefault();
    if (indicatorId === "") return;
    const indicator = indicators.find((i) => i.id === indicatorId);
    await queue.add({
      indicator: indicatorId,
      indicator_code: indicator?.code || String(indicatorId),
      period_year: Number(year),
      period_quarter: quarter ? Number(quarter) : null,
      dimension,
      category,
      value,
    });
    setValue("");
    setQuarter("");
    setDimension("");
    setCategory("");
    await refresh();
  }

  const selected = indicators.find((i) => i.id === indicatorId);

  return (
    <div>
      <div className="d-flex align-items-center justify-content-between mb-3">
        <h1 className="h3 fw-semibold mb-0">{t("collect.title")}</h1>
        <span className={`badge ${online ? "bg-success" : "bg-secondary"}`}>
          {online ? t("collect.online") : t("collect.offline")}
        </span>
      </div>

      {message && <div className="alert alert-info py-2 small">{message}</div>}

      {canEnter ? (
        <form onSubmit={onAdd} className="card mb-4">
          <div className="card-body">
            <div className="row g-3 align-items-end">
              <div className="col-12 col-md-4">
                <label className="form-label">{t("collect.indicator")}</label>
                <select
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
                <label className="form-label">{t("me.field.year")}</label>
                <input
                  type="number"
                  required
                  value={year}
                  onChange={(e) => setYear(e.target.value)}
                  className="form-control"
                />
              </div>
              <div className="col-6 col-md-2">
                <label className="form-label">{t("me.field.quarter")}</label>
                <select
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
                <label className="form-label">{t("me.field.dimension")}</label>
                <select
                  value={dimension}
                  onChange={(e) => {
                    setDimension(e.target.value);
                    setCategory("");
                  }}
                  className="form-select"
                >
                  <option value="">Total</option>
                  {(selected?.disaggregations || []).map((d) => (
                    <option key={d} value={d}>
                      {d}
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
                  />
                </div>
              )}
              <div className="col-6 col-md-2">
                <label className="form-label">{t("me.field.value")}</label>
                <input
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
          Your role can view collected data but not enter values.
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
                () => setMessage("The template could not be downloaded."),
              )
            }
          >
            <i className="bi bi-download me-1" /> Template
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
                      {r.dimension ? `${r.dimension}: ${r.category}` : "Total"}
                    </td>
                    <td className="text-secondary">{r.value}</td>
                    <td>
                      {r.status === "error" ? (
                        <span className="badge bg-danger" title={r.error}>
                          error
                        </span>
                      ) : (
                        <span className="badge bg-warning text-dark">pending</span>
                      )}
                      <button
                        className="btn btn-sm btn-link text-danger"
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
