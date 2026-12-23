/** Report filters shared by the Reports page (see backend apps/reporting/filters.py). */

export type FilterKey =
  | "year"
  | "quarter"
  | "framework"
  | "sector"
  | "ministry"
  | "funding_source"
  | "program";

export type Filters = Partial<Record<FilterKey, string>>;

export const FRAMEWORKS = [
  { value: "sdp", label: "SDP 2011–2030" },
  { value: "mtp", label: "MTP 2026–2030" },
  { value: "sdg", label: "SDGs" },
  { value: "asean", label: "ASEAN" },
];

export const FILTER_LABEL: Record<FilterKey, string> = {
  year: "year",
  quarter: "quarter",
  framework: "framework",
  sector: "sector",
  ministry: "ministry",
  funding_source: "funding source",
  program: "programme",
};

/** Query string of the chosen filters a report supports (others would be refused). */
export function query(filters: Filters, supported: readonly string[], extra: Record<string, string> = {}) {
  const params = new URLSearchParams(extra);
  for (const [key, value] of Object.entries(filters)) {
    if (value && supported.includes(key)) params.set(key, value);
  }
  // A quarter means nothing without its year.
  if (!params.get("year")) params.delete("quarter");
  return params.toString();
}

/** Filters chosen that a report does not use, to say so beside it. */
export function ignored(filters: Filters, supported: readonly string[]): string[] {
  return (Object.keys(filters) as FilterKey[]).filter((k) => filters[k] && !supported.includes(k)).map((k) => FILTER_LABEL[k]);
}
