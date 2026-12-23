"use client";

import { IndicatorTable } from "@/components/programmes/IndicatorTable";
import { pct, usd, type Branch } from "@/lib/programmes";
import { useI18n } from "@/lib/i18n";

export type LinkKind = "indicators" | "budget-allocations";

interface Props {
  branch: Branch;
  year: number;
  programmeId: number | null;
  programmes: { id: number; title: string }[];
  /** Show the programme of every record as a field, where the user may change it. */
  editing: boolean;
  mayLinkIndicator: (ministry: number) => boolean;
  mayLinkBudget: (ministry: number) => boolean;
  onLink: (kind: LinkKind, id: number, programme: number | null) => void;
}

/** The indicators and budget lines of one programme (or of no programme). */
export function ResultsBranch(props: Props) {
  const { t } = useI18n();
  const { branch, year, programmeId, programmes, editing, mayLinkIndicator, mayLinkBudget, onLink } = props;

  const linkCell = (kind: LinkKind, id: number, name: string, allowed: boolean) =>
    editing && (
      <td style={{ minWidth: 200 }}>
        {allowed ? (
          <select
            className="form-select form-select-sm"
            aria-label={t("Programme of {name}", { name })}
            value={programmeId ?? ""}
            onChange={(e) => onLink(kind, id, e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">{t("Not linked")}</option>
            {programmes.map((p) => (
              <option key={p.id} value={p.id}>{p.title}</option>
            ))}
          </select>
        ) : (
          <span className="text-secondary">{t("No permission")}</span>
        )}
      </td>
    );

  return (
    <>
      <IndicatorTable
        indicators={branch.indicators}
        extra={
          editing
            ? {
                header: t("Programme"),
                cell: (i) => linkCell("indicators", i.id, i.name, mayLinkIndicator(i.ministry)),
              }
            : undefined
        }
      />

      {branch.allocations.length === 0 ? (
        <p className="small text-secondary mb-0">{t("No budget lines in")} {year}.</p>
      ) : (
        <div className="table-responsive">
          <table className="table table-sm align-middle mb-0 small">
            <thead>
              <tr>
                <th scope="col">{t("Budget line")} {year}</th>
                <th scope="col">{t("Funding source")}</th>
                <th scope="col" className="text-end">{t("Budget")}</th>
                <th scope="col" className="text-end">{t("Spent")}</th>
                <th scope="col" className="text-end">{t("Execution")}</th>
                {editing && <th scope="col">{t("Programme")}</th>}
              </tr>
            </thead>
            <tbody>
              {branch.allocations.map((a) => (
                <tr key={a.id}>
                  <td style={{ minWidth: 200 }}>
                    {a.title}
                    <div className="text-secondary">{a.ministry_name}</div>
                  </td>
                  <td>{a.funding_source_name}</td>
                  <td className="text-end text-nowrap">{usd(a.budget)}</td>
                  <td className="text-end text-nowrap">{usd(a.spent)}</td>
                  <td className="text-end text-nowrap">{pct(a.execution_rate)}</td>
                  {linkCell("budget-allocations", a.id, a.title, mayLinkBudget(a.ministry))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
