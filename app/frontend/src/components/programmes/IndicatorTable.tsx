import Link from "next/link";
import type { ReactNode } from "react";

import { ProgressBar } from "@/components/projects/ProjectBits";
import { num, type IndicatorRow } from "@/lib/programmes";
import { useI18n } from "@/lib/i18n";
import { recordPath } from "@/lib/recordPath";

function withYear(value: string | null, year: number | null) {
  return value === null ? "—" : `${num(value)}${year ? ` (${year})` : ""}`;
}

/** Baseline, current value, target and achievement per indicator. */
export function IndicatorTable({
  indicators,
  extra,
}: {
  indicators: IndicatorRow[];
  extra?: { header: string; cell: (indicator: IndicatorRow) => ReactNode };
}) {
  const { t } = useI18n();
  if (indicators.length === 0) return <p className="small text-secondary mb-3">{t("No indicators linked.")}</p>;
  return (
    <div className="table-responsive mb-3">
      <table className="table table-sm align-middle mb-0 small">
        <thead>
          <tr>
            <th scope="col">{t("Indicator")}</th>
            <th scope="col" className="text-end">{t("Baseline")}</th>
            <th scope="col" className="text-end">{t("Current")}</th>
            <th scope="col" className="text-end">{t("Target")}</th>
            <th scope="col" style={{ minWidth: 160 }}>{t("Achievement")}</th>
            {extra && <th scope="col">{extra.header}</th>}
          </tr>
        </thead>
        <tbody>
          {indicators.map((i) => (
            <tr key={i.id}>
              <td style={{ minWidth: 200 }}>
                <Link href={recordPath("/planning/indicators", i.id, i.name)}>{i.name}</Link>
                <div className="text-secondary">{i.unit} · {i.ministry_name}</div>
              </td>
              <td className="text-end text-nowrap">{withYear(i.baseline_value, i.baseline_year)}</td>
              <td className="text-end text-nowrap fw-medium">
                {i.latest_value === null ? t("No data") : `${num(i.latest_value)} (${i.latest_period})`}
                {i.older && <span className="d-block fw-normal text-secondary">{t("no value for this year")}</span>}
              </td>
              <td className="text-end text-nowrap">{withYear(i.target_value, i.target_year)}</td>
              <td><ProgressBar label={t("Baseline to target")} value={i.achievement} /></td>
              {extra?.cell(i)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
