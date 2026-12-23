"use client";

import { useEffect, useId, useState } from "react";

import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

/** The year selector of the main pages, with what a year means on this one. */
export function YearSelect({
  year,
  onChange,
  note,
  latest,
}: {
  year: number | null;
  onChange: (year: number | null) => void;
  note: string;
  /** Name of the first choice, if it is not simply the latest data. */
  latest?: string;
}) {
  const { t } = useI18n();
  const id = useId();
  const [years, setYears] = useState<number[]>([]);

  useEffect(() => {
    apiFetch<number[]>("/api/years/")
      .then(setYears)
      .catch(() => {});
  }, []);

  // A link may ask for a year without data.
  const offered = year && !years.includes(year) ? [...years, year].sort((a, b) => b - a) : years;
  return (
    <div className="d-flex flex-wrap align-items-center column-gap-3 row-gap-1 mb-3">
      <div className="d-flex align-items-center gap-2">
        <label className="small text-secondary" htmlFor={id}>{t("c.year")}</label>
        <select
          id={id}
          className="form-select form-select-sm w-auto"
          value={year ?? ""}
          onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
          aria-describedby={`${id}-note`}
        >
          <option value="">{latest ?? t("Latest data")}</option>
          {offered.map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
      </div>
      <p id={`${id}-note`} className="small text-secondary mb-0" style={{ flex: "1 1 260px" }}>{note}</p>
    </div>
  );
}
