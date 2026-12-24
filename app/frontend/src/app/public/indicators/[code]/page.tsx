"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import ExportButtons from "@/components/export/ExportButtons";
import { AchievementBar } from "@/components/public/AchievementBar";
import styles from "@/components/public/public.module.css";
import { StatusChip } from "@/components/public/StatusChip";
import { API_BASE, ApiError, apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { fmt, usePublicText, type PublicIndicatorDetail } from "@/lib/publicText";

export default function PublicIndicatorPage() {
  const { code } = useParams<{ code: string }>();
  const t = usePublicText();
  const { locale, t: phrase } = useI18n();
  const [data, setData] = useState<PublicIndicatorDetail | null>(null);
  const [error, setError] = useState<"missing" | "failed" | null>(null);
  const chartRef = useRef<HTMLDivElement>(null);
  // Points at their place in time: a year's value mid-year, a quarter's mid-quarter,
  // so annual and quarterly values are spaced truthfully.
  const points = useMemo(
    () => (data?.series ?? []).map((p) => ({ ...p, x: p.year + (p.quarter ? (p.quarter - 0.5) / 4 : 0.5) })),
    [data],
  );
  const years = useMemo(() => {
    if (!points.length) return [] as number[];
    const first = Math.floor(points[0].x);
    return Array.from({ length: Math.floor(points[points.length - 1].x) - first + 1 }, (_, i) => first + i);
  }, [points]);

  useEffect(() => {
    apiFetch<PublicIndicatorDetail>(`/api/open-data/indicators/${encodeURIComponent(code)}/`)
      .then(setData)
      .catch((err) => setError(err instanceof ApiError && err.status === 404 ? "missing" : "failed"));
  }, [code]);

  const back = (
    <Link href="/public" className="small">
      ← {t("back")}
    </Link>
  );
  if (error || !data)
    return (
      <div className="container-xl py-4">
        {back}
        <div className={`${styles.panel} mt-3`} role={error ? "alert" : "status"}>
          {error ? t(error === "missing" ? "notFound" : "loadError") : phrase("common.loading")}
        </div>
      </div>
    );

  const facts: [string, string | null][] = [
    [t("ministry"), data.ministry],
    [t("sector"), data.sector && phrase(data.sector)],
    [t("framework"), data.framework && data.goal ? `${data.framework}: ${data.goal}` : data.framework],
    [t("formula"), data.formula || null],
    [t("code"), data.code],
    [t("yearlyTargets"), data.yearly_targets && `${data.yearly_targets}; ${data.final_target_year ?? ""}: ${fmt(data.final_target, locale)}`],
  ];

  const name = phrase(data.name);
  const unit = phrase(data.unit);
  const number = (value: number | null) => `${fmt(value, locale)}${value !== null && data.unit === "%" ? "%" : ""}`;
  const figures: [string, number | null, string | number | null][] = [
    [t("latest"), data.latest, data.latest_period],
    [t("baseline"), data.baseline, data.baseline_year],
    [t("target"), data.target, data.target_year],
  ];

  return (
    <div className="container-xl py-4">
      {back}
      <div className="d-flex flex-wrap justify-content-between align-items-start gap-2 mt-2 mb-3">
        <div className={styles.text}>
          <h1 className="h3 fw-bold mb-1">{name}</h1>
          {data.description.split("\n").map((line, n) => (
            <p key={n} className={n ? "small text-secondary mb-0" : "mb-1"}>{phrase(line)}</p>
          ))}
        </div>
        <a className="btn btn-sm btn-outline-secondary" href={`${API_BASE}/api/open-data/values/?fmt=csv&indicator=${encodeURIComponent(data.code)}`}>
          <i className="bi bi-download me-1" aria-hidden="true" />
          {t("downloadCsv")}
        </a>
      </div>

      <div className={`${styles.panel} mb-3`}>
        <div className="row g-3 align-items-center">
          {figures.filter(([, value], n) => n === 0 || value !== null).map(([label, value, when]) => (
            <div key={label} className="col-6 col-md">
              <div className="small text-secondary">{label}{when ? ` (${when})` : ""}</div>
              <span className={styles.big}>{number(value)}</span>
              {data.unit !== "%" && value !== null && <span className="small"> {unit}</span>}
            </div>
          ))}
          <div className="col-12 col-md-4">
            <StatusChip status={data.status} />
            <AchievementBar achievement={data.achievement} expected={data.expected} status={data.status} />
          </div>
        </div>
      </div>

      <div className="row g-3 mb-3">
        <div className="col-lg-8">
          <div className="card h-100" ref={chartRef}>
            <div className="card-body">
              <div className="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
                <h2 className="h6 mb-0">
                  {t("trend")}
                  <span className="d-none exporting-only"> · {name} ({unit})</span>
                </h2>
                {data.series.length > 1 && <ExportButtons target={chartRef} title={`${data.code}`} formats={["png", "jpg"]} label={t("chart")} />}
              </div>
              {data.series.length === 0 ? (
                <p className="small text-secondary mb-0">{t(data.totals_hidden ? "totalsHidden" : "status.no_data")}</p>
              ) : (
                <figure className="mb-0" aria-label={`${t("trend")}: ${data.series.map((p) => `${p.period} ${p.value}`).join(", ")}`}>
                  <ResponsiveContainer width="100%" height={260}>
                    <LineChart data={points} margin={{ top: 16, right: 16, left: 0, bottom: 0 }}>
                      <CartesianGrid vertical={false} stroke="var(--bs-border-color-translucent)" />
                      <XAxis type="number" dataKey="x" domain={[years[0], years[years.length - 1] + 1]} ticks={years.map((y) => y + 0.5)} tickFormatter={(x: number) => String(Math.floor(x))} tick={{ fontSize: 12, fill: "var(--bs-secondary-color)" }} tickLine={false} axisLine={{ stroke: "var(--bs-border-color)" }} />
                      <YAxis tick={{ fontSize: 12, fill: "var(--bs-secondary-color)" }} tickLine={false} axisLine={false} width="auto" tickFormatter={(v: number) => v.toLocaleString("en-US")} domain={["auto", "auto"]} />
                      <Tooltip
                        labelFormatter={(_, payload) => payload?.[0]?.payload?.period ?? ""}
                        formatter={(v) => [`${fmt(Number(v), locale)} ${unit}`, t("value")]}
                        contentStyle={{ background: "var(--bs-body-bg)", borderColor: "var(--bs-border-color)", fontSize: 12 }}
                      />
                      {data.baseline !== null && (
                        <ReferenceLine y={data.baseline} ifOverflow="extendDomain" stroke="var(--bs-secondary-color)" strokeDasharray="2 4"
                          label={{ value: `${t("baseline")} ${fmt(data.baseline, locale)}`, position: "insideBottomRight", fontSize: 11, fill: "var(--bs-secondary-color)" }} />
                      )}
                      {data.target !== null && (
                        <ReferenceLine y={data.target} ifOverflow="extendDomain" stroke="var(--bs-emphasis-color)" strokeDasharray="6 4"
                          label={{ value: `${t("target")} ${fmt(data.target, locale)}`, position: "insideTopRight", fontSize: 11, fill: "var(--bs-emphasis-color)" }} />
                      )}
                      <Line type="linear" dataKey="value" stroke="var(--viz-series-1, #257de0)" strokeWidth={2} dot={{ r: 4, strokeWidth: 2, fill: "var(--bs-body-bg)" }} isAnimationActive={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </figure>
              )}
            </div>
          </div>
        </div>
        <div className="col-lg-4">
          <div className="card h-100">
            <div className="card-body">
              <h2 className="h6">{t("value")}{data.unit !== "%" && ` (${unit})`}</h2>
              <table className="table table-sm small mb-0">
                <thead>
                  <tr>
                    <th scope="col">{t("period")}</th>
                    <th scope="col" className="text-end">{t("value")}</th>
                  </tr>
                </thead>
                <tbody>
                  {[...data.series].reverse().map((p) => (
                    <tr key={p.period}>
                      <td>{p.period}</td>
                      <td className="text-end">{number(p.value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      <div className="row g-3">
        <div className="col-12">
          <div className="card">
            <div className="card-body">
              <h2 className="h6">{t("facts")}</h2>
              <dl className="row row-cols-1 row-cols-md-2 row-cols-lg-4 g-3 small mb-0">
                {facts
                  .filter(([, v]) => v)
                  .map(([k, v]) => (
                    <div key={k} className="col">
                      <dt className="fw-normal text-secondary">{k}</dt>
                      <dd className="mb-0">{v}</dd>
                    </div>
                  ))}
              </dl>
            </div>
          </div>
        </div>
        {data.breakdowns.map((b) => (
          <div key={b.dimension} className="col-md-6 col-lg-4">
            <div className="card">
              <div className="card-body">
                <h2 className="h6">
                  {t("breakdown")}: {phrase(b.label)} <span className="fw-normal text-secondary">({b.period})</span>
                </h2>
                <table className="table table-sm small mb-0">
                  <thead>
                    <tr>
                      <th scope="col">{t("group")}</th>
                      <th scope="col" className="text-end">{t("value")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {b.rows.map((r) => (
                      <tr key={r.category}>
                        <td>{r.category}</td>
                        <td className="text-end">{r.value === null ? <span className="text-secondary">{t("hidden")}</span> : number(r.value)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        ))}
      </div>

      <p className="small text-secondary mt-4 mb-0">
        {(data.totals_hidden || data.breakdowns.some((b) => b.rows.some((r) => r.value === null))) && `${t("hiddenNote").replace("{n}", String(data.small_group_threshold))} `}
        <Link href="/public/about#status">{t("readAbout")}</Link>
      </p>
    </div>
  );
}
