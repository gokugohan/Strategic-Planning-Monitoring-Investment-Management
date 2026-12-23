"use client";

import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { ProgressBar } from "@/components/projects/ProjectBits";
import { pct, usd, usdShort, type Sector, type TrendPoint } from "@/lib/programmes";
import { useI18n } from "@/lib/i18n";

function TrendTooltip({ active, payload }: { active?: boolean; payload?: { payload: TrendPoint }[] }) {
  const { t } = useI18n();
  const point = active ? payload?.[0]?.payload : undefined;
  if (!point) return null;
  return (
    <div className="bg-body text-body border shadow-sm rounded px-2 py-1 small">
      <div className="fw-semibold">{point.year}</div>
      {Number(point.budget) === 0 ? (
        <div>{t("No budget recorded")}</div>
      ) : (
        <>
          <div>{t("Budget")} {usd(point.budget)}</div>
          <div>
            {t("Spent")} {usd(point.spent)} ({pct(point.execution_rate)})
          </div>
        </>
      )}
    </div>
  );
}

/** Budget per year. The same figures are in the table of the sector's section. */
function BudgetTrend({ trend, name }: { trend: TrendPoint[]; name: string }) {
  const { t } = useI18n();
  const data = trend.map((t) => ({ ...t, amount: Number(t.budget) }));
  const tick = { fontSize: 11, fill: "var(--bs-secondary-color)" };
  return (
    <figure className="mb-0 mt-3">
      <figcaption className="small text-secondary mb-1">
        {t("Budget")} {data[0].year}–{data[data.length - 1].year}
      </figcaption>
      {data.some((d) => d.amount > 0) ? (
        <div role="img" aria-label={`${name}: ${data.map((d) => `${d.year} ${usdShort(d.amount)}`).join(", ")}`}>
          <ResponsiveContainer width="100%" height={110}>
            <BarChart data={data} margin={{ top: 4, right: 0, left: 0, bottom: 0 }} accessibilityLayer={false}>
              <XAxis
                dataKey="year"
                interval={0}
                tickLine={false}
                axisLine={{ stroke: "var(--bs-border-color)" }}
                tick={tick}
              />
              <YAxis
                width={48}
                tickCount={3}
                tickLine={false}
                axisLine={false}
                tickFormatter={(v: number) => usdShort(v)}
                tick={tick}
              />
              <Tooltip content={<TrendTooltip />} cursor={{ fill: "var(--bs-tertiary-bg)" }} />
              <Bar
                dataKey="amount"
                name={t("c.budget")}
                fill="var(--viz-series-1)"
                maxBarSize={24}
                radius={[4, 4, 0, 0]}
                isAnimationActive={false}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="small text-secondary fst-italic">{t("No budget recorded in these years.")}</div>
      )}
    </figure>
  );
}

export function SectorCard({ sector, year, onOpen }: { sector: Sector; year: number; onOpen: () => void }) {
  const { t } = useI18n();
  const count = sector.programmes.length;
  return (
    <div className="card h-100">
      <div className="card-body d-flex flex-column">
        <h2 className="h6 fw-semibold mb-2">{sector.name}</h2>
        <div className="small text-secondary">{t("Budget")} {year}</div>
        <div className="fs-4 fw-semibold lh-sm mb-2" title={usd(sector.budget)}>
          {Number(sector.budget) ? usdShort(sector.budget) : t("None recorded")}
        </div>
        <ProgressBar label={t("Execution rate")} value={sector.execution_rate} />
        <BudgetTrend trend={sector.trend} name={sector.name} />
        <div className="small text-secondary mt-3 mb-3">
          {t("Programmes: {n}", { n: count })} · {t("indicators with data: {a} of {b}", { a: sector.with_data, b: sector.indicator_count })}
        </div>
        <button type="button" className="btn btn-sm btn-outline-primary mt-auto align-self-start" onClick={onOpen}>
          {t("View results chain")}
          <span className="visually-hidden"> {t("of")} {sector.name}</span>
        </button>
      </div>
    </div>
  );
}
