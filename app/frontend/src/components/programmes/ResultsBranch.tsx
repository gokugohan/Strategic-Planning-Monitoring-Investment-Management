"use client";

import Link from "next/link";

import { ProgressBar } from "@/components/projects/ProjectBits";
import { num, pct, usd, type Branch } from "@/lib/programmes";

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

function withYear(value: string | null, year: number | null) {
  return value === null ? "—" : `${num(value)}${year ? ` (${year})` : ""}`;
}

/** The indicators and budget lines of one programme (or of no programme). */
export function ResultsBranch(props: Props) {
  const { branch, year, programmeId, programmes, editing, mayLinkIndicator, mayLinkBudget, onLink } = props;

  const linkCell = (kind: LinkKind, id: number, name: string, allowed: boolean) =>
    editing && (
      <td style={{ minWidth: 200 }}>
        {allowed ? (
          <select
            className="form-select form-select-sm"
            aria-label={`Programme of ${name}`}
            value={programmeId ?? ""}
            onChange={(e) => onLink(kind, id, e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">Not linked</option>
            {programmes.map((p) => (
              <option key={p.id} value={p.id}>{p.title}</option>
            ))}
          </select>
        ) : (
          <span className="text-secondary">No permission</span>
        )}
      </td>
    );

  return (
    <>
      {branch.indicators.length === 0 ? (
        <p className="small text-secondary mb-3">No indicators linked.</p>
      ) : (
        <div className="table-responsive mb-3">
          <table className="table table-sm align-middle mb-0 small">
            <thead>
              <tr>
                <th scope="col">Indicator</th>
                <th scope="col" className="text-end">Baseline</th>
                <th scope="col" className="text-end">Current</th>
                <th scope="col" className="text-end">Target</th>
                <th scope="col" style={{ minWidth: 160 }}>Achievement</th>
                {editing && <th scope="col">Programme</th>}
              </tr>
            </thead>
            <tbody>
              {branch.indicators.map((i) => (
                <tr key={i.id}>
                  <td style={{ minWidth: 200 }}>
                    <Link href={`/dashboard/indicators/${i.id}`}>{i.name}</Link>
                    <div className="text-secondary">{i.unit} · {i.ministry_name}</div>
                  </td>
                  <td className="text-end text-nowrap">{withYear(i.baseline_value, i.baseline_year)}</td>
                  <td className="text-end text-nowrap fw-medium">
                    {i.latest_value === null ? "No data" : `${num(i.latest_value)} (${i.latest_period})`}
                  </td>
                  <td className="text-end text-nowrap">{withYear(i.target_value, i.target_year)}</td>
                  <td><ProgressBar label="Baseline to target" value={i.achievement} /></td>
                  {linkCell("indicators", i.id, i.name, mayLinkIndicator(i.ministry))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {branch.allocations.length === 0 ? (
        <p className="small text-secondary mb-0">No budget lines in {year}.</p>
      ) : (
        <div className="table-responsive">
          <table className="table table-sm align-middle mb-0 small">
            <thead>
              <tr>
                <th scope="col">Budget line {year}</th>
                <th scope="col">Funding source</th>
                <th scope="col" className="text-end">Budget</th>
                <th scope="col" className="text-end">Spent</th>
                <th scope="col" className="text-end">Execution</th>
                {editing && <th scope="col">Programme</th>}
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
