"use client";

import { FRAMEWORKS, type FilterKey, type Filters } from "@/lib/reports";
import { useI18n } from "@/lib/i18n";

export interface Option {
  id: number;
  name: string;
}

interface Props {
  filters: Filters;
  onChange: (next: Filters) => void;
  sectors: Option[];
  ministries: Option[];
  /** Ministry users see only their own ministry's data anyway. */
  national: boolean;
}

const thisYear = new Date().getFullYear();
const YEARS = Array.from({ length: 8 }, (_, i) => String(thisYear + 1 - i));

export function FilterBar({ filters, onChange, sectors, ministries, national }: Props) {
  const { t } = useI18n();
  function set(key: FilterKey, value: string) {
    const next = { ...filters, [key]: value };
    if (key === "year" && !value) next.quarter = "";
    onChange(next);
  }
  const chosen = Object.values(filters).some(Boolean);

  return (
    <div className="card mb-4">
      <div className="card-body">
        <div className="d-flex justify-content-between align-items-baseline mb-2">
          <h2 className="h6 mb-0">{t("Filters")}</h2>
          {chosen && (
            <button type="button" className="btn btn-link btn-sm p-0" onClick={() => onChange({})}>
              {t("Clear filters")}
            </button>
          )}
        </div>
        <div className="row g-3">
          <div className="col-6 col-md-4 col-xl">
            <label className="form-label small text-secondary mb-1" htmlFor="f-year">{t("Year")}</label>
            <select id="f-year" className="form-select form-select-sm" value={filters.year ?? ""} onChange={(e) => set("year", e.target.value)}>
              <option value="">{t("Latest data")}</option>
              {YEARS.map((y) => <option key={y} value={y}>{y}</option>)}
            </select>
          </div>
          <div className="col-6 col-md-4 col-xl">
            <label className="form-label small text-secondary mb-1" htmlFor="f-quarter">{t("Quarter")}</label>
            <select id="f-quarter" className="form-select form-select-sm" value={filters.quarter ?? ""} disabled={!filters.year} onChange={(e) => set("quarter", e.target.value)}>
              <option value="">{t("Whole year")}</option>
              {[1, 2, 3, 4].map((q) => <option key={q} value={q}>Q{q}</option>)}
            </select>
          </div>
          <div className="col-6 col-md-4 col-xl">
            <label className="form-label small text-secondary mb-1" htmlFor="f-framework">{t("Framework")}</label>
            <select id="f-framework" className="form-select form-select-sm" value={filters.framework ?? ""} onChange={(e) => set("framework", e.target.value)}>
              <option value="">{t("All frameworks")}</option>
              {FRAMEWORKS.map((f) => <option key={f.value} value={f.value}>{t(f.label)}</option>)}
            </select>
          </div>
          <div className="col-6 col-md-6 col-xl">
            <label className="form-label small text-secondary mb-1" htmlFor="f-sector">{t("Sector")}</label>
            <select id="f-sector" className="form-select form-select-sm" value={filters.sector ?? ""} onChange={(e) => set("sector", e.target.value)}>
              <option value="">{t("All sectors")}</option>
              {sectors.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </div>
          {national && (
            <div className="col-12 col-md-6 col-xl-3">
              <label className="form-label small text-secondary mb-1" htmlFor="f-ministry">{t("Ministry")}</label>
              <select id="f-ministry" className="form-select form-select-sm" value={filters.ministry ?? ""} onChange={(e) => set("ministry", e.target.value)}>
                <option value="">{t("All ministries")}</option>
                {ministries.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
              </select>
            </div>
          )}
        </div>
        <p className="small text-secondary mt-2 mb-0">
          {t("A year or quarter gives each indicator as it stood at the end of that period; budget reports show that fiscal year.")}
        </p>
      </div>
    </div>
  );
}
