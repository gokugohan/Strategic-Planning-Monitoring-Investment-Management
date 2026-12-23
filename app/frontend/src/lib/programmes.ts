/* Types and formatting for the Government Programmes dashboard. */

import { ApiError } from "./api";
import { serverText } from "./i18n";

export interface Money {
  budget: string;
  spent: string;
  execution_rate: number | null;
}

export interface IndicatorSummary {
  indicator_count: number;
  with_data: number;
  achievement: number | null;
}

export interface IndicatorRow {
  id: number;
  code: string;
  name: string;
  unit: string;
  ministry: number;
  ministry_name: string;
  baseline_value: string | null;
  baseline_year: number | null;
  target_value: string | null;
  target_year: number | null;
  latest_value: string | null;
  latest_period: string | null;
  older: boolean;
  achievement: number | null;
}

export interface AllocationRow extends Money {
  id: number;
  title: string;
  ministry: number;
  ministry_name: string;
  funding_source_name: string;
}

export interface Branch extends Money, IndicatorSummary {
  indicators: IndicatorRow[];
  allocations: AllocationRow[];
}

export interface Programme extends Branch {
  id: number;
  title: string;
  description: string;
  ministry: number;
  ministry_name: string;
  objective: number | null;
  path: string[];
  status: string;
  status_display: string;
  target_year: number | null;
  budget_ceiling: string | null;
}

export interface TrendPoint extends Money {
  year: number;
}

export interface Sector extends Money, IndicatorSummary {
  id: number | null;
  name: string;
  trend: TrendPoint[];
  programmes: Programme[];
  unlinked: Branch;
}

export interface ProgrammeDashboard {
  year: number;
  years: number[];
  national: boolean;
  totals: Money & IndicatorSummary & { programme_count: number };
  sectors: Sector[];
}

export const PROGRAMME_STATUSES = [
  { value: "draft", label: "Draft" },
  { value: "on_track", label: "On Track" },
  { value: "at_risk", label: "At Risk" },
  { value: "delayed", label: "Delayed" },
  { value: "completed", label: "Completed" },
  { value: "cancelled", label: "Cancelled" },
];

/** Status colours always come with an icon and the status name. */
export const STATUS_META: Record<string, { tone: string; icon: string }> = {
  draft: { tone: "secondary", icon: "bi-pencil" },
  on_track: { tone: "success", icon: "bi-check-circle" },
  at_risk: { tone: "warning", icon: "bi-exclamation-triangle" },
  delayed: { tone: "danger", icon: "bi-clock-history" },
  completed: { tone: "info", icon: "bi-flag" },
  cancelled: { tone: "secondary", icon: "bi-x-circle" },
};

export const usd = (v: string | number) =>
  Number(v).toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

export const usdShort = (v: string | number) =>
  Number(v).toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    notation: "compact",
    maximumFractionDigits: 1,
  });

export const pct = (v: number | null) => (v === null ? "—" : `${v}%`);

export const num = (v: string | null) =>
  v === null ? "—" : Number(v).toLocaleString("en-US", { maximumFractionDigits: 4 });

/** The server's own message when there is one. */
export function errorText(err: unknown, fallback: string): string {
  if (err instanceof ApiError && err.data && typeof err.data === "object") {
    const text = Object.values(err.data as Record<string, unknown>)
      .flat()
      .filter((p) => typeof p === "string")
      .map((p) => serverText(p))
      .join(" ");
    if (text) return text;
  }
  return fallback;
}
