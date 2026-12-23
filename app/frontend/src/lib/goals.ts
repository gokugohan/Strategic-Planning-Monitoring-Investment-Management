/** Goal detail (TOR: Mid-Term Goals and Goal Detail modules). */

import type { IndicatorRow } from "@/lib/programmes";

export interface Goal {
  id: number;
  code: string;
  title: string;
  description: string;
  framework: string;
  framework_display: string;
  ministry: number;
  ministry_name: string;
  status: string;
  status_display: string;
  target_year: number | null;
  supporting_ministries: number[];
  supporting_ministry_names: string[];
  other_institutions: string;
}

export interface Milestone {
  id: number;
  goal: number;
  title: string;
  description: string;
  due_date: string;
  status: "planned" | "in_progress" | "completed" | "cancelled";
  status_display: string;
  completed_on: string | null;
  responsible: number | null;
  responsible_name: string | null;
  overdue: boolean;
}

export interface ProgressUpdate {
  id: number;
  goal: number;
  report_date: string;
  status: string;
  status_display: string;
  summary: string;
  challenges: string;
  next_steps: string;
  recorded_by_name: string | null;
}

export interface GoalOverview {
  goal: Goal;
  /** False for a partner who reads the goal through what it funds. */
  monitoring_visible: boolean;
  can_edit: boolean;
  can_monitor: boolean;
  chain: {
    id: number;
    code: string;
    title: string;
    status: string;
    objectives: { id: number; title: string; status: string; programmes: { id: number; title: string }[] }[];
  }[];
  indicators: IndicatorRow[];
  indicator_summary: { indicator_count: number; with_data: number; achievement: number | null };
  milestones: { total: number; completed: number; overdue: number; next_due: { title: string; due_date: string } | null };
  latest_update: ProgressUpdate | null;
}

export const MILESTONE_STATUSES = [
  { value: "planned", label: "Planned" },
  { value: "in_progress", label: "In progress" },
  { value: "completed", label: "Completed" },
  { value: "cancelled", label: "Cancelled" },
] as const;

export const UPDATE_STATUSES = [
  { value: "on_track", label: "On track" },
  { value: "at_risk", label: "At risk" },
  { value: "delayed", label: "Delayed" },
  { value: "completed", label: "Completed" },
  { value: "cancelled", label: "Cancelled" },
] as const;

/** Plan status: icon + label, colour from the status palette on the icon only. */
export const PLAN_STATUS: Record<string, { icon: string; color: string }> = {
  draft: { icon: "bi-pencil-square", color: "var(--bs-secondary-color)" },
  on_track: { icon: "bi-arrow-right-circle-fill", color: "#0aac23" },
  at_risk: { icon: "bi-exclamation-triangle-fill", color: "#fbb315" },
  delayed: { icon: "bi-x-circle-fill", color: "#dc3c3d" },
  completed: { icon: "bi-check-circle-fill", color: "#0aac23" },
  cancelled: { icon: "bi-slash-circle", color: "var(--bs-secondary-color)" },
};

export function day(iso: string | null | undefined) {
  if (!iso) return "—";
  return new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-GB");
}

export function todayIso() {
  const d = new Date();
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((n) => String(n).padStart(2, "0")).join("-");
}
