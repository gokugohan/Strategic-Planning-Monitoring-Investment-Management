import { IndicatorCell, MissingData } from "@/components/inclusion/PairTable";
import { ProgressBar } from "@/components/projects/ProjectBits";
import { difference, type CrossDimension, type CrossIndicator, type Group } from "@/lib/crossCutting";
import { num } from "@/lib/programmes";

/** Highest and lowest municipality per indicator. */
export function MunicipalityTable({
  dimension,
  indicators,
}: {
  dimension: CrossDimension;
  indicators: CrossIndicator[];
}) {
  const shown = indicators.filter((i) => i.breakdowns.municipality);
  const cell = (g: Group) => (
    <>
      {num(g.value)}
      <div className="text-secondary">{g.label}</div>
    </>
  );
  return (
    <>
      {shown.length > 0 && (
        <div className="table-responsive">
          <table className="table table-sm align-middle small mb-0">
            <thead>
              <tr>
                <th scope="col">Indicator</th>
                <th scope="col">Period</th>
                <th scope="col" className="text-end">Lowest</th>
                <th scope="col" className="text-end">Highest</th>
                <th scope="col">Difference</th>
                <th scope="col" className="text-end">Municipalities reported</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((i) => {
                const b = i.breakdowns.municipality!;
                const sorted = [...b.groups].sort((x, y) => Number(x.value) - Number(y.value));
                return (
                  <tr key={i.id}>
                    <IndicatorCell indicator={i} />
                    <td className="text-nowrap">{b.period}</td>
                    <td className="text-end">{cell(sorted[0])}</td>
                    <td className="text-end">{cell(sorted[sorted.length - 1])}</td>
                    <td className="fw-medium">{b.gap === null ? "—" : difference(b.gap, i.unit)}</td>
                    <td className="text-end">
                      {b.groups.length} of {dimension.categories.length}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <MissingData
        indicators={indicators.filter((i) => i.planned.includes("municipality") && !i.breakdowns.municipality)}
      />
    </>
  );
}

/** One chosen group (e.g. women, or Ermera) against the country and the target. */
export function GroupTable({
  dimension,
  category,
  indicators,
}: {
  dimension: CrossDimension;
  category: string;
  indicators: CrossIndicator[];
}) {
  const find = (i: CrossIndicator) => i.breakdowns[dimension.code]?.groups.find((g) => g.code === category);
  const shown = indicators.filter(find);
  return (
    <>
      {shown.length === 0 ? (
        <p className="small text-secondary mb-0">No indicator has data for this group yet.</p>
      ) : (
        <div className="table-responsive">
          <table className="table table-sm align-middle small mb-0">
            <thead>
              <tr>
                <th scope="col">Indicator</th>
                <th scope="col" className="text-end">This group</th>
                <th scope="col" className="text-end">National</th>
                <th scope="col">Difference</th>
                <th scope="col" className="text-end">National target</th>
                <th scope="col" style={{ minWidth: 160 }}>Achievement</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((i) => {
                const b = i.breakdowns[dimension.code]!;
                const g = find(i)!;
                return (
                  <tr key={i.id}>
                    <IndicatorCell indicator={i} />
                    <td className="text-end text-nowrap fw-medium">
                      {num(g.value)} ({b.period})
                    </td>
                    <td className="text-end text-nowrap">
                      {b.total === null ? "No data" : `${num(b.total)} (${b.total_period})`}
                    </td>
                    <td>
                      {g.gap_to_total === null ? (
                        <span className="text-secondary">{i.is_rate ? "—" : "Not comparable (not a rate)"}</span>
                      ) : (
                        <>
                          {difference(g.gap_to_total, i.unit, true)}
                          {g.behind_total !== null && Number(g.gap_to_total) !== 0 && (
                            <div className="text-secondary">
                              <i
                                className={`bi ${g.behind_total ? "bi-exclamation-triangle" : "bi-check-circle"} me-1`}
                                aria-hidden="true"
                              />
                              {g.behind_total ? "Behind the country" : "Ahead of the country"}
                            </div>
                          )}
                        </>
                      )}
                    </td>
                    <td className="text-end text-nowrap">
                      {i.target_value === null
                        ? "—"
                        : `${num(i.target_value)}${i.target_year ? ` (${i.target_year})` : ""}`}
                    </td>
                    <td><ProgressBar label="National baseline to target" value={g.achievement} /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <MissingData indicators={indicators.filter((i) => i.planned.includes(dimension.code) && !find(i))} />
    </>
  );
}
