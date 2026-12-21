"use client";

import { ProgrammeForm } from "@/components/programmes/ProgrammeForm";
import { ResultsBranch, type LinkKind } from "@/components/programmes/ResultsBranch";
import { pct, STATUS_META, usd, usdShort, type Programme, type Sector } from "@/lib/programmes";

function StatusBadge({ programme }: { programme: Programme }) {
  const { tone, icon } = STATUS_META[programme.status] ?? STATUS_META.draft;
  return (
    <span className={`badge rounded-pill text-${tone}-emphasis bg-${tone}-subtle border border-${tone}-subtle`}>
      <i className={`bi ${icon} me-1`} aria-hidden="true" />
      {programme.status_display}
    </span>
  );
}

function Figures({ items }: { items: [string, string][] }) {
  return (
    <span className="d-flex flex-wrap column-gap-3 small text-secondary">
      {items.map(([label, value]) => (
        <span key={label}>
          {label} <span className="fw-medium text-body">{value}</span>
        </span>
      ))}
    </span>
  );
}

export interface SectionProps {
  year: number;
  isOpen: (key: string) => boolean;
  toggle: (key: string) => void;
  editingId: number | null;
  setEditingId: (id: number | null) => void;
  mayEditProgramme: (ministry: number) => boolean;
  onSaved: (message: string) => void;
  links: {
    programmes: { id: number; title: string }[];
    editing: boolean;
    mayLinkIndicator: (ministry: number) => boolean;
    mayLinkBudget: (ministry: number) => boolean;
    onLink: (kind: LinkKind, id: number, programme: number | null) => void;
  };
}

function ProgrammeBlock({ programme: p, ...props }: SectionProps & { programme: Programme }) {
  const { year, isOpen, toggle, editingId, setEditingId, mayEditProgramme, onSaved, links } = props;
  const key = `programme-${p.id}`;
  const open = isOpen(key);
  return (
    <div className="border rounded mb-3">
      <h4 className="mb-0 fs-6">
        <button
          type="button"
          className="btn w-100 text-start border-0 px-3 py-2"
          aria-expanded={open}
          onClick={() => toggle(key)}
        >
          <span className="d-flex flex-wrap align-items-center gap-2">
            <i className={`bi ${open ? "bi-chevron-down" : "bi-chevron-right"}`} aria-hidden="true" />
            <span className="fw-medium">{p.title}</span>
            <StatusBadge programme={p} />
          </span>
          <span className="d-block mt-1 ps-4">
            <Figures
              items={[
                [`Budget ${year}`, usdShort(p.budget)],
                ["Execution", pct(p.execution_rate)],
                ["Indicators", String(p.indicator_count)],
                ["Avg. achievement", pct(p.achievement)],
              ]}
            />
          </span>
        </button>
      </h4>
      {open && (
        <div className="px-3 pb-3 pt-2 border-top">
          <div className="d-flex flex-wrap justify-content-between gap-2 mb-3 small text-secondary">
            <div>
              {p.path.length > 0 ? (
                ["Goal", "Outcome", "Objective"].map((level, i) => (
                  <div key={level}>
                    {level}: <span className="text-body">{p.path[i]}</span>
                  </div>
                ))
              ) : (
                <div>Not linked to an objective.</div>
              )}
              <div>
                {p.ministry_name}
                {p.target_year ? ` · Target year ${p.target_year}` : ""}
                {p.budget_ceiling ? ` · Budget ceiling ${usd(p.budget_ceiling)}` : ""}
              </div>
              {p.description && <div className="mt-1">{p.description}</div>}
            </div>
            {mayEditProgramme(p.ministry) && editingId !== p.id && (
              <button
                type="button"
                className="btn btn-outline-secondary btn-sm align-self-start"
                onClick={() => setEditingId(p.id)}
              >
                Edit programme
              </button>
            )}
          </div>
          {editingId === p.id && (
            <ProgrammeForm programme={p} onSaved={onSaved} onCancel={() => setEditingId(null)} />
          )}
          <ResultsBranch branch={p} programmeId={p.id} year={year} {...links} />
        </div>
      )}
    </div>
  );
}

export const sectorKey = (s: Sector) => `sector-${s.id ?? "none"}`;

/** One sector of the results chain: programmes, unlinked records, yearly budget. */
export function SectorSection({ sector: s, ...props }: SectionProps & { sector: Sector }) {
  const { year, isOpen, toggle, links } = props;
  const key = sectorKey(s);
  const open = isOpen(key);
  const hasUnlinked = s.unlinked.indicators.length + s.unlinked.allocations.length > 0;
  return (
    <section id={key} className="card mb-2" style={{ scrollMarginTop: 80 }}>
      <h3 className="mb-0 fs-6">
        <button
          type="button"
          id={`${key}-toggle`}
          className="btn w-100 text-start d-flex flex-wrap align-items-center gap-2 p-3 border-0"
          aria-expanded={open}
          onClick={() => toggle(key)}
        >
          <i className={`bi ${open ? "bi-chevron-down" : "bi-chevron-right"}`} aria-hidden="true" />
          <span className="fw-semibold me-auto">{s.name}</span>
          <Figures
            items={[
              ["Programmes", String(s.programmes.length)],
              ["Budget", usdShort(s.budget)],
              ["Execution", pct(s.execution_rate)],
              ["Avg. achievement", pct(s.achievement)],
            ]}
          />
        </button>
      </h3>
      {open && (
        <div className="card-body border-top">
          {s.programmes.length === 0 && (
            <p className="small text-secondary">No programmes in this sector yet.</p>
          )}
          {s.programmes.map((p) => (
            <ProgrammeBlock key={p.id} programme={p} {...props} />
          ))}
          {hasUnlinked && (
            <div className="border rounded p-3 mb-3">
              <h4 className="fs-6 fw-medium">Not linked to a programme</h4>
              <ResultsBranch branch={s.unlinked} programmeId={null} year={year} {...links} />
            </div>
          )}
          <div className="table-responsive">
            <table className="table table-sm small mb-0">
              <caption className="caption-top small">Sector budget by year (USD)</caption>
              <thead>
                <tr>
                  <th scope="col">Year</th>
                  <th scope="col" className="text-end">Budget</th>
                  <th scope="col" className="text-end">Spent</th>
                  <th scope="col" className="text-end">Execution</th>
                </tr>
              </thead>
              <tbody>
                {s.trend.map((y) => (
                  <tr key={y.year}>
                    <th scope="row" className="fw-normal">{y.year}</th>
                    <td className="text-end">{Number(y.budget) ? usd(y.budget) : "—"}</td>
                    <td className="text-end">{Number(y.budget) ? usd(y.spent) : "—"}</td>
                    <td className="text-end">{pct(y.execution_rate)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
