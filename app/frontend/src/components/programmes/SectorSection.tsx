"use client";

import { ProgrammeForm } from "@/components/programmes/ProgrammeForm";
import { ProgrammeReportButton } from "@/components/programmes/ProgrammeReportButton";
import { ResultsBranch, type LinkKind } from "@/components/programmes/ResultsBranch";
import { StatusBadge } from "@/components/programmes/StatusBadge";
import { pct, usd, usdShort, type Programme, type Sector } from "@/lib/programmes";
import { useI18n } from "@/lib/i18n";

export function Figures({ items }: { items: [string, string][] }) {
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
  const { t } = useI18n();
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
            <StatusBadge status={p.status} label={t(p.status_display)} />
          </span>
          <span className="d-block mt-1 ps-4">
            <Figures
              items={[
                [t("Budget {year}", { year }), usdShort(p.budget)],
                [t("Execution"), pct(p.execution_rate)],
                [t("Indicators"), String(p.indicator_count)],
                [t("Avg. achievement"), pct(p.achievement)],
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
                [t("Goal"), t("Outcome"), t("Objective")].map((level, i) => (
                  <div key={level}>
                    {level}: <span className="text-body">{p.path[i]}</span>
                  </div>
                ))
              ) : (
                <div>{t("Not linked to an objective.")}</div>
              )}
              <div>
                {p.ministry_name}
                {p.target_year ? t(" · Target year {target_year}", { target_year: p.target_year }) : ""}
                {p.budget_ceiling ? t(" · Budget ceiling {a}", { a: usd(p.budget_ceiling) }) : ""}
              </div>
              {p.description && <div className="mt-1">{p.description}</div>}
            </div>
            <div className="d-flex flex-wrap gap-2 align-self-start" data-export-ignore>
              <ProgrammeReportButton id={p.id} year={year} />
              {mayEditProgramme(p.ministry) && editingId !== p.id && (
                <button type="button" className="btn btn-outline-secondary btn-sm" onClick={() => setEditingId(p.id)}>
                  {t("Edit programme")}
                </button>
              )}
            </div>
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
  const { t } = useI18n();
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
              [t("Programmes"), String(s.programmes.length)],
              [t("Budget"), usdShort(s.budget)],
              [t("Execution"), pct(s.execution_rate)],
              [t("Avg. achievement"), pct(s.achievement)],
            ]}
          />
        </button>
      </h3>
      {open && (
        <div className="card-body border-top">
          {s.programmes.length === 0 && (
            <p className="small text-secondary">{t("No programmes in this sector yet.")}</p>
          )}
          {s.programmes.map((p) => (
            <ProgrammeBlock key={p.id} programme={p} {...props} />
          ))}
          {hasUnlinked && (
            <div className="border rounded p-3 mb-3">
              <h4 className="fs-6 fw-medium">{t("Not linked to a programme")}</h4>
              <ResultsBranch branch={s.unlinked} programmeId={null} year={year} {...links} />
            </div>
          )}
          <div className="table-responsive">
            <table className="table table-sm small mb-0">
              <caption className="caption-top small">{t("Sector budget by year (USD)")}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("Year")}</th>
                  <th scope="col" className="text-end">{t("Budget")}</th>
                  <th scope="col" className="text-end">{t("Spent")}</th>
                  <th scope="col" className="text-end">{t("Execution")}</th>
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
