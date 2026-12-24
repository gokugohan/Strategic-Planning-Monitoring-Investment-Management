"use client";

/*
 * Public dashboard (TOR Deliverable 4): the indicators national planning staff
 * have published, colour-coded by progress, for anyone without logging in.
 */

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { AchievementBar } from "@/components/public/AchievementBar";
import { Sparkline } from "@/components/public/Sparkline";
import { StatusChip } from "@/components/public/StatusChip";
import { ReferenceCard } from "@/components/References";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { fmt, STATUS_ORDER, STATUS_STYLE, usePublicText, type PublicDashboard, type Status } from "@/lib/publicText";

export default function PublicDashboardPage() {
  const t = usePublicText();
  const { locale } = useI18n();
  const [data, setData] = useState<PublicDashboard | null>(null);
  const [failed, setFailed] = useState(false);
  const [framework, setFramework] = useState("");
  const [sector, setSector] = useState("");
  const [status, setStatus] = useState<Status | "">("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    apiFetch<PublicDashboard>("/api/open-data/dashboard/").then(setData).catch(() => setFailed(true));
  }, []);

  const shown = useMemo(() => {
    if (!data) return [];
    const q = search.trim().toLowerCase();
    return data.indicators.filter(
      (i) =>
        (!framework || i.framework_code === framework) &&
        (!sector || String(i.sector_id) === sector) &&
        (!status || i.status === status) &&
        (!q || i.name.toLowerCase().includes(q) || i.code.toLowerCase().includes(q)),
    );
  }, [data, framework, sector, status, search]);

  if (failed) return <div className="alert alert-warning">{t("loadError")}</div>;
  if (!data) return <div className="text-secondary">…</div>;

  const counts = data.summary.by_status;

  return (
    <div>
      <h1 className="h3 fw-semibold mb-1">{t("title")}</h1>
      <p className="text-secondary mb-4">{t("subtitle")}</p>

      {data.summary.indicators === 0 ? (
        <div className="card">
          <div className="card-body text-secondary">{t("nonePublished")}</div>
        </div>
      ) : (
        <>
          <div className="row g-3 mb-4">
            <div className="col-6 col-md-4 col-xl-2">
              <div className="card h-100">
                <div className="card-body py-3">
                  <div className="small text-secondary">{t("indicators")}</div>
                  <div className="fs-3 fw-semibold">{data.summary.indicators}</div>
                  <div className="small text-secondary">
                    {data.summary.with_data} {t("withData")}
                  </div>
                </div>
              </div>
            </div>
            {STATUS_ORDER.filter((s) => counts[s]).map((s) => (
              <div key={s} className="col-6 col-md-4 col-xl-2">
                <button
                  type="button"
                  className={`card h-100 w-100 text-start ${status === s ? "border-primary border-2" : ""}`}
                  onClick={() => setStatus(status === s ? "" : s)}
                  aria-pressed={status === s}
                >
                  <div className="card-body py-3">
                    <StatusChip status={s} />
                    <div className="fs-3 fw-semibold">{counts[s]}</div>
                  </div>
                </button>
              </div>
            ))}
          </div>

          <div className="row g-2 mb-3 align-items-end">
            <div className="col-12 col-md-4">
              <label className="form-label small text-secondary mb-1" htmlFor="p-search">{t("search")}</label>
              <input id="p-search" type="search" className="form-control form-control-sm" value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <div className="col-6 col-md-3">
              <label className="form-label small text-secondary mb-1" htmlFor="p-framework">{t("framework")}</label>
              <select id="p-framework" className="form-select form-select-sm" value={framework} onChange={(e) => setFramework(e.target.value)}>
                <option value="">{t("allFrameworks")}</option>
                {data.frameworks.map((f) => <option key={f.code} value={f.code}>{f.label} ({f.count})</option>)}
              </select>
            </div>
            <div className="col-6 col-md-3">
              <label className="form-label small text-secondary mb-1" htmlFor="p-sector">{t("sector")}</label>
              <select id="p-sector" className="form-select form-select-sm" value={sector} onChange={(e) => setSector(e.target.value)}>
                <option value="">{t("allSectors")}</option>
                {data.sectors.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.count})</option>)}
              </select>
            </div>
            <div className="col-12 col-md-2">
              <label className="form-label small text-secondary mb-1" htmlFor="p-status">{t("status")}</label>
              <select id="p-status" className="form-select form-select-sm" value={status} onChange={(e) => setStatus(e.target.value as Status | "")}>
                <option value="">{t("allStatuses")}</option>
                {STATUS_ORDER.map((s) => <option key={s} value={s}>{t(`status.${s}`)}</option>)}
              </select>
            </div>
          </div>

          {shown.length === 0 ? (
            <p className="text-secondary">{t("noneMatch")}</p>
          ) : (
            <div className="row g-3">
              {shown.map((i) => (
                <div key={i.code} className="col-md-6 col-xl-4">
                  <div className="card h-100" style={{ borderTop: `3px solid ${STATUS_STYLE[i.status].color}` }}>
                    <div className="card-body d-flex flex-column gap-2">
                      <div className="d-flex justify-content-between gap-2">
                        <StatusChip status={i.status} />
                        {i.framework && <span className="small text-secondary text-end">{i.framework}</span>}
                      </div>
                      <div>
                        <h2 className="h6 mb-1">
                          <Link href={`/public/indicators/${encodeURIComponent(i.code)}`} className="stretched-link text-body">
                            {i.name}
                          </Link>
                        </h2>
                        <div className="small text-secondary">{i.ministry}</div>
                      </div>
                      <div className="d-flex align-items-end justify-content-between gap-2">
                        <div>
                          <div className="small text-secondary">
                            {t("latest")}
                            {i.latest_period ? ` (${i.latest_period})` : ""}
                          </div>
                          <div className="fs-5 fw-semibold">
                            {fmt(i.latest, locale)} <span className="fs-6 fw-normal text-secondary">{i.latest !== null ? i.unit : ""}</span>
                          </div>
                        </div>
                        <Sparkline values={i.series.map((p) => p.value)} />
                      </div>
                      <AchievementBar achievement={i.achievement} expected={i.expected} status={i.status} />
                      <div className="small text-secondary mt-auto">
                        {t("baseline")} {fmt(i.baseline, locale)}
                        {i.baseline_year ? ` (${i.baseline_year})` : ""} → {t("target")} {fmt(i.target, locale)}
                        {i.target_year ? ` (${i.target_year})` : ""}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="small text-secondary mt-4">
            <p className="mb-1">
              <strong>{t("methodTitle")}.</strong> {t("method")}
            </p>
            <p className="mb-0">
              {t("checked")} {t("hiddenNote").replace("{n}", String(data.small_group_threshold))} {t("dataAsOf")} {new Date(data.generated).toLocaleString(locale === "en" ? "en-GB" : "pt-PT", { dateStyle: "medium", timeStyle: "short" })}.
            </p>
          </div>
          <ReferenceCard list={data.references} />
        </>
      )}
    </div>
  );
}
