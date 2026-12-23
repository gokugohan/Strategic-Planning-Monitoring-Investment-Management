/* Types and wording for the sectoral and cross-cutting dashboards. */

import type { IndicatorRow, IndicatorSummary } from "./programmes";

export interface SectorGoal extends IndicatorSummary {
  id: number;
  code: string;
  title: string;
  ministry_name: string;
  led_here: boolean;
  status: string;
  status_display: string;
  target_year: number | null;
  indicators: IndicatorRow[];
}

export interface FrameworkBlock extends IndicatorSummary {
  code: string;
  label: string;
  goals: SectorGoal[];
}

export interface SectorDashboard {
  national: boolean;
  frameworks: { code: string; label: string }[];
  sectors: { id: number | null; name: string; frameworks: FrameworkBlock[]; unlinked: IndicatorRow[] }[];
}

export type DimensionCode = "sex" | "disability" | "municipality";

export interface Group {
  code: string;
  label: string;
  value: string;
  achievement: number | null;
  gap_to_total: string | null;
  behind_total: boolean | null;
}

export interface Breakdown {
  period: string;
  total: string | null;
  total_period: string | null;
  groups: Group[];
  gap: string | null;
  behind: string | null;
}

export interface CrossIndicator {
  id: number;
  code: string;
  name: string;
  unit: string;
  direction: string;
  direction_display: string;
  is_rate: boolean;
  ministry_name: string;
  sector: number | null;
  sector_name: string;
  target_value: string | null;
  target_year: number | null;
  planned: DimensionCode[];
  breakdowns: Record<DimensionCode, Breakdown | null>;
}

export interface CrossDimension {
  code: DimensionCode;
  label: string;
  categories: { code: string; label: string }[];
  planned: number;
  with_data: number;
}

export interface CrossDashboard {
  national: boolean;
  dimensions: CrossDimension[];
  indicators: CrossIndicator[];
}

/** A difference in the indicator's unit; between percentages, in points. */
export function difference(value: string, unit: string, t: (text: string) => string, signed = false): string {
  const n = Number(value);
  const text = Math.abs(n).toLocaleString("en-US", { maximumFractionDigits: 2 });
  const sign = signed && n !== 0 ? (n > 0 ? "+" : "−") : "";
  return `${sign}${text} ${unit === "%" ? t("points") : unit}`;
}
