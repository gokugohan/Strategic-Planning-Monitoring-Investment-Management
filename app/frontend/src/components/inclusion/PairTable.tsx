import Link from "next/link";

import { difference, type CrossDimension, type CrossIndicator } from "@/lib/crossCutting";
import { num } from "@/lib/programmes";
import { useI18n } from "@/lib/i18n";
import { recordPath } from "@/lib/recordPath";

const COLOURS = ["var(--viz-series-1)", "var(--viz-series-2)"];

export function IndicatorCell({ indicator: i }: { indicator: CrossIndicator }) {
  const { t } = useI18n();
  return (
    <td style={{ minWidth: 200 }}>
      <Link href={recordPath("/planning/indicators", i.id, i.name)}>{i.name}</Link>
      <div className="text-secondary">
        {i.unit} · {t(i.direction_display)}
      </div>
    </td>
  );
}

/** Indicators that should have this breakdown but have no data for it yet. */
export function MissingData({ indicators }: { indicators: CrossIndicator[] }) {
  const { t } = useI18n();
  if (indicators.length === 0) return null;
  return (
    <p className="small text-secondary mt-2 mb-0">
      {t("No data yet:")}{" "}
      {indicators.map((i, n) => (
        <span key={i.id}>
          {n > 0 && ", "}
          <Link href={recordPath("/planning/indicators", i.id, i.name)}>{i.name}</Link>
        </span>
      ))}
    </p>
  );
}

/** Two groups per indicator on one scale; the line between them is the gap. */
export function PairTable({ dimension, indicators }: { dimension: CrossDimension; indicators: CrossIndicator[] }) {
  const { t } = useI18n();
  const [first, second] = dimension.categories;
  const shown = indicators.filter((i) => i.breakdowns[dimension.code]);
  return (
    <>
      {shown.length > 0 && (
        <div className="table-responsive">
          <table className="table table-sm align-middle small mb-0">
            <thead>
              <tr>
                <th scope="col">{t("Indicator")}</th>
                <th scope="col">{t("Period")}</th>
                {dimension.categories.map((c, n) => (
                  <th key={c.code} scope="col" className="text-end text-nowrap">
                    <span
                      className="d-inline-block rounded-circle me-1"
                      style={{ width: 9, height: 9, background: COLOURS[n] }}
                      aria-hidden="true"
                    />
                    {t(c.label)}
                  </th>
                ))}
                <th scope="col" style={{ minWidth: 160 }}>{t("Comparison")}</th>
                <th scope="col">{t("Gap")}</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((i) => {
                const b = i.breakdowns[dimension.code]!;
                const of = (code: string) => b.groups.find((g) => g.code === code);
                const values = [first, second].map((c) => of(c.code)?.value ?? null);
                const present = values.filter((v) => v !== null).map(Number);
                // Percentages on 0–100; other units on 0 to the larger value.
                const max = i.unit === "%" ? 100 : Math.max(...present, 0);
                const canDraw = max > 0 && present.every((v) => v >= 0 && v <= max);
                const at = (v: number) => (v / max) * 100;
                const behind = b.behind && of(b.behind)?.label;
                return (
                  <tr key={i.id}>
                    <IndicatorCell indicator={i} />
                    <td className="text-nowrap">{b.period}</td>
                    {values.map((v, n) => (
                      <td key={n} className="text-end">{v === null ? t("No data") : num(v)}</td>
                    ))}
                    <td>
                      {canDraw && (
                        <div className="px-2" aria-hidden="true">
                          <div className="position-relative" style={{ height: 14 }}>
                            <span
                              className="position-absolute start-0 end-0 top-50"
                              style={{ height: 1, background: "var(--bs-border-color)" }}
                            />
                            {present.length === 2 && (
                              <span
                                className="position-absolute top-50 translate-middle-y"
                                style={{
                                  left: `${at(Math.min(...present))}%`,
                                  width: `${at(Math.abs(present[0] - present[1]))}%`,
                                  height: 2,
                                  background: "var(--bs-secondary-color)",
                                }}
                              />
                            )}
                            {values.map(
                              (v, n) =>
                                v !== null && (
                                  <span
                                    key={n}
                                    className="position-absolute top-50 translate-middle rounded-circle"
                                    style={{
                                      left: `${at(Number(v))}%`,
                                      width: 12,
                                      height: 12,
                                      background: COLOURS[n],
                                      border: "2px solid var(--bs-card-bg)",
                                    }}
                                  />
                                ),
                            )}
                          </div>
                        </div>
                      )}
                    </td>
                    <td>
                      {b.gap === null ? (
                        <span className="text-secondary">{t("Needs both groups")}</span>
                      ) : Number(b.gap) === 0 ? (
                        t("Equal")
                      ) : (
                        <>
                          <span className="fw-medium">{difference(b.gap, i.unit, t)}</span>
                          {behind && <div className="text-secondary">{t(behind)} {t("behind")}</div>}
                        </>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <MissingData
        indicators={indicators.filter((i) => i.planned.includes(dimension.code) && !i.breakdowns[dimension.code])}
      />
      {shown.length === 0 && indicators.every((i) => !i.planned.includes(dimension.code)) && (
        <p className="small text-secondary mb-0">{t("No indicator is broken down this way.")}</p>
      )}
    </>
  );
}
