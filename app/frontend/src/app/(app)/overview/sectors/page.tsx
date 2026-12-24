"use client";

/*
 * Sectoral dashboard (TOR, dashboard 3): how far each sector is towards the
 * targets of a framework (SDP by default), and the goals and indicators of the
 * chosen sector.
 */

import { useEffect, useRef, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { IndicatorTable } from "@/components/programmes/IndicatorTable";
import { StatusBadge } from "@/components/programmes/StatusBadge";
import ExportButtons from "@/components/export/ExportButtons";
import { YearSelect } from "@/components/YearSelect";
import { apiFetch } from "@/lib/api";
import type { SectorDashboard } from "@/lib/crossCutting";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { errorText, pct } from "@/lib/programmes";
import { useYear, withYear } from "@/lib/year";

export default function SectorsPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const pageRef = useRef<HTMLDivElement>(null);
  const [data, setData] = useState<SectorDashboard | null>(null);
  const [error, setError] = useState("");
  const [year, setYear] = useYear();
  const [framework, setFramework] = useState("sdp");
  const [chosen, setChosen] = useState<number | null | undefined>(undefined);

  useEffect(() => {
    let current = true;
    setError("");
    apiFetch<SectorDashboard>(withYear("/api/dashboard/sectors/", year))
      .then((d) => current && setData(d))
      .catch((err) => current && setError(errorText(err, t("Could not load the sectors."))));
    return () => {
      current = false;
    };
  }, [year]);

  if (!data)
    return error ? (
      <LoadFailed text={error} />
    ) : (
      <div className="text-secondary">{t("common.loading")}</div>
    );

  const rows = data.sectors.map((s) => ({
    ...s,
    block: s.frameworks.find((f) => f.code === framework)!,
  }));
  // Until one is chosen: the first sector with goals in this framework.
  const sector =
    rows.find((s) => s.id === chosen) ?? rows.find((s) => s.block.goals.length > 0) ?? rows[0];
  const frameworkLabel = data.frameworks.find((f) => f.code === framework)?.label;

  return (
    <div ref={pageRef}>
      <div className="d-flex flex-wrap align-items-start justify-content-between gap-2">
        <h1 className="h3 fw-semibold mb-1">{t("nav.sectors")}</h1>
        <ExportButtons target={pageRef} title={`${t("nav.sectors")}${year ? ` ${year}` : ""}`} />
      </div>
      <p className="text-secondary small">
        {t("Goals, targets and indicators of each sector.")}
        {!data.national && user?.ministry && ` ${t("Showing only your ministry's data.")}`}
      </p>

      <YearSelect
        year={year}
        onChange={setYear}
        note={t("A year shows the results at its end, against the targets of that year. The status of a goal is today's.")}
      />

      <div className="mb-3" style={{ maxWidth: 420 }}>
        <label className="form-label small text-secondary mb-1" htmlFor="sector-framework">
          {t("Framework")}
        </label>
        <select
          id="sector-framework"
          className="form-select"
          value={framework}
          onChange={(e) => setFramework(e.target.value)}
        >
          {data.frameworks.map((f) => (
            <option key={f.code} value={f.code}>
              {t(f.label)}
            </option>
          ))}
        </select>
      </div>

      {!sector ? (
        <div className="alert alert-info">{t("No goals or indicators yet.")}</div>
      ) : (
        <div className="row g-3">
          <div className="col-lg-4">
            <div className="card">
              <div className="card-body">
                <h2 className="h6 fw-semibold mb-1">{t("Average achievement by sector")}</h2>
                <p className="small text-secondary mb-2">{t("From baseline to target. Choose a sector for its goals.")}</p>
                <div className="d-grid gap-1">
                  {rows.map((s) => (
                    <button
                      key={s.id ?? "none"}
                      type="button"
                      aria-pressed={s.id === sector.id}
                      className={`btn text-start p-2 border ${
                        s.id === sector.id ? "bg-body-secondary border-secondary" : "border-0"
                      }`}
                      onClick={() => setChosen(s.id)}
                    >
                      <span className="d-flex justify-content-between gap-2 small">
                        <span className={s.id === sector.id ? "fw-semibold" : ""}>{s.name}</span>
                        <span className="fw-medium">{pct(s.block.achievement)}</span>
                      </span>
                      <span className="progress d-flex my-1" style={{ height: 6 }} aria-hidden="true">
                        <span
                          className="progress-bar"
                          style={{ width: `${s.block.achievement ?? 0}%`, background: "var(--viz-series-1)" }}
                        />
                      </span>
                      <span className="d-block small text-secondary">
                        {t("Goals: {n}", { n: s.block.goals.length })} ·{" "}
                        {t("indicators with data: {a} of {b}", { a: s.block.with_data, b: s.block.indicator_count })}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <div className="col-lg-8">
            <h2 className="h5 fw-semibold mb-1">{sector.name}</h2>
            <p className="small text-secondary">{frameworkLabel}</p>
            {sector.block.goals.length === 0 && (
              <div className="card mb-3">
                <div className="card-body small text-secondary">{t("This sector has no goals in this framework.")}</div>
              </div>
            )}
            {sector.block.goals.map((g) => (
              <section key={g.id} className="card mb-3">
                <div className="card-body pb-1">
                  <div className="d-flex flex-wrap align-items-start justify-content-between gap-2">
                    <h3 className="h6 fw-semibold mb-0">
                      {g.code && <span className="text-secondary me-2">{g.code}</span>}
                      {g.title}
                    </h3>
                    <StatusBadge status={g.status} label={`${t(g.status_display)}${year ? ` (${t("today")})` : ""}`} />
                  </div>
                  <p className="small text-secondary mt-1">
                    {g.ministry_name}
                    {g.target_year ? ` · ${t("c.targetYear")}: ${g.target_year}` : ""} · {t("Average achievement")}{" "}
                    <span className="fw-medium text-body">{pct(g.achievement)}</span>
                    {!g.led_here && ` · ${t("Led by another sector; only this sector's indicators are shown")}`}
                  </p>
                  <IndicatorTable indicators={g.indicators} />
                </div>
              </section>
            ))}
            {sector.unlinked.length > 0 && (
              <section className="card mb-3">
                <div className="card-body pb-1">
                  <h3 className="h6 fw-semibold">{t("Indicators not linked to a goal")}</h3>
                  <IndicatorTable indicators={sector.unlinked} />
                </div>
              </section>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
