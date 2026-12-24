"use client";

/*
 * Cross-cutting dashboard (TOR, dashboard 5): parity gaps and inclusion
 * indicators with rapid filters for sex, disability status and municipality.
 * A value is broken down by one characteristic at a time, so choosing one
 * filter replaces the other; the sector filter combines with either.
 */

import { useEffect, useMemo, useRef, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { GroupTable, MunicipalityTable } from "@/components/inclusion/GroupTables";
import { PairTable } from "@/components/inclusion/PairTable";
import ExportButtons from "@/components/export/ExportButtons";
import { apiFetch } from "@/lib/api";
import type { CrossDashboard, DimensionCode } from "@/lib/crossCutting";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";

const HEADINGS: Record<DimensionCode, string> = {
  sex: "Women and men",
  disability: "People with and without disability",
  municipality: "Municipalities",
};

export default function InclusionPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const pageRef = useRef<HTMLDivElement>(null);
  const [data, setData] = useState<CrossDashboard | null>(null);
  const [error, setError] = useState("");
  const [group, setGroup] = useState<{ dimension: DimensionCode; category: string } | null>(null);
  const [sector, setSector] = useState("");

  useEffect(() => {
    apiFetch<CrossDashboard>("/api/dashboard/cross-cutting/")
      .then(setData)
      .catch((err) => setError(errorText(err, t("Could not load the dashboard."))));
  }, []);

  const sectors = useMemo(
    () => [...new Set((data?.indicators ?? []).map((i) => i.sector_name))].sort(),
    [data],
  );

  if (!data)
    return error ? (
      <LoadFailed text={error} />
    ) : (
      <div className="text-secondary">{t("common.loading")}</div>
    );

  const indicators = data.indicators.filter((i) => !sector || i.sector_name === sector);
  const chosen = group && data.dimensions.find((d) => d.code === group.dimension);
  const chosenLabel = chosen?.categories.find((c) => c.code === group?.category)?.label;
  // Only where one group can be called behind: rates with a wanted direction.
  const compared = indicators.filter(
    (i) => i.is_rate && i.direction !== "neutral" && (i.breakdowns.sex?.gap ?? null) !== null,
  );
  const womenBehind = compared.filter((i) => i.breakdowns.sex?.behind === "female").length;

  return (
    <div ref={pageRef}>
      <div className="d-flex flex-wrap align-items-start justify-content-between gap-2">
        <h1 className="h3 fw-semibold mb-1">{t("nav.inclusion")}</h1>
        <ExportButtons target={pageRef} title={t("nav.inclusion")} />
      </div>
      <p className="text-secondary small">
        {t("Differences between groups, from the latest data of each indicator.")}
        {!data.national && user?.ministry && ` ${t("Showing only your ministry's data.")}`}
      </p>

      <div className="card mb-3">
        <div className="card-body">
          <div className="row g-3 align-items-end">
            {data.dimensions.map((d) => (
              <div key={d.code} className="col-6 col-lg">
                <label className="form-label small text-secondary mb-1" htmlFor={`filter-${d.code}`}>
                  {t(d.label)}
                </label>
                <select
                  id={`filter-${d.code}`}
                  className="form-select form-select-sm"
                  value={group?.dimension === d.code ? group.category : ""}
                  onChange={(e) =>
                    setGroup(e.target.value ? { dimension: d.code, category: e.target.value } : null)
                  }
                >
                  <option value="">{t("All")}</option>
                  {d.categories.map((c) => (
                    <option key={c.code} value={c.code}>
                      {t(c.label)}
                    </option>
                  ))}
                </select>
              </div>
            ))}
            <div className="col-6 col-lg">
              <label className="form-label small text-secondary mb-1" htmlFor="filter-sector">
                {t("Sector")}
              </label>
              <select
                id="filter-sector"
                className="form-select form-select-sm"
                value={sector}
                onChange={(e) => setSector(e.target.value)}
              >
                <option value="">{t("All")}</option>
                {sectors.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </div>
            {(group || sector) && (
              <div className="col-auto">
                <button
                  type="button"
                  className="btn btn-sm btn-outline-secondary"
                  onClick={() => {
                    setGroup(null);
                    setSector("");
                  }}
                >
                  {t("Clear filters")}
                </button>
              </div>
            )}
          </div>
          <div className="form-text">
            {t("Data is recorded by one characteristic at a time, so sex, disability and municipality cannot be combined.")}
          </div>
        </div>
      </div>

      {indicators.length === 0 ? (
        <div className="alert alert-info">{t("No indicators are broken down by sex, disability or municipality yet.")}</div>
      ) : chosen && group ? (
        <section className="card mb-3">
          <div className="card-body">
            <h2 className="h6 fw-semibold">{chosenLabel} {t("compared with the country")}</h2>
            <GroupTable dimension={chosen} category={group.category} indicators={indicators} />
          </div>
        </section>
      ) : (
        <>
          <div className="row row-cols-2 row-cols-lg-4 g-3 mb-3">
            {[
              [t("Women behind men"), compared.length ? t("c.of", { a: womenBehind, b: compared.length }) : t("No data")],
              ...data.dimensions.map((d) => [
                t("With data by {a}", { a: t(d.label).toLowerCase() }),
                t("c.of", {
                  a: indicators.filter((i) => i.breakdowns[d.code]).length,
                  b: indicators.filter((i) => i.planned.includes(d.code) || i.breakdowns[d.code]).length,
                }),
              ]),
            ].map(([label, value]) => (
              <div key={label} className="col">
                <div className="card h-100">
                  <div className="card-body py-3">
                    <div className="small text-secondary">{label}</div>
                    <div className="fs-4 fw-semibold lh-sm">{value}</div>
                    <div className="small text-secondary">{t("indicators")}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
          {data.dimensions.map((d) => (
            <section key={d.code} className="card mb-3">
              <div className="card-body">
                <h2 className="h6 fw-semibold">{t(HEADINGS[d.code])}</h2>
                {d.code === "municipality" ? (
                  <MunicipalityTable dimension={d} indicators={indicators} />
                ) : (
                  <PairTable dimension={d} indicators={indicators} />
                )}
              </div>
            </section>
          ))}
        </>
      )}
    </div>
  );
}
