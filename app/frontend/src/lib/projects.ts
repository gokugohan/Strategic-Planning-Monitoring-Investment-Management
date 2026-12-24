/* Investment project implementation (Spec §8.9): shared types and labels. */

export const STAGES = [
  { code: "planning", label: "Planning" },
  { code: "design", label: "Design" },
  { code: "procurement", label: "Procurement" },
  { code: "construction", label: "Construction" },
  { code: "implementation", label: "Implementation" },
  { code: "maintenance", label: "Maintenance" },
] as const;

export type StageCode = (typeof STAGES)[number]["code"];

export type ScheduleStatus = "not_reported" | "not_started" | "on_track" | "at_risk" | "delayed" | "completed";

export interface Schedule {
  status: ScheduleStatus;
  overdue_milestones: number;
  expected_progress: number | null;
  days_late: number;
}

export interface Project {
  id: number;
  code: string;
  title: string;
  description: string;
  ministry: number;
  ministry_name: string;
  program_title: string | null;
  municipality_name: string | null;
  latitude: string | null;
  longitude: string | null;
  estimated_cost: string | null;
  allocated: string;
  committed: string;
  spent: string;
  financial_progress: number | null;
  stage: StageCode | "";
  stage_display: string;
  physical_progress: number | null;
  planned_start: string | null;
  planned_end: string | null;
  actual_start: string | null;
  actual_end: string | null;
  lacks_dates: boolean;
  schedule: Schedule;
  publication: "" | "waiting" | "published";
  next_milestone: { id: number; title: string; due_date: string } | null;
  updated_at: string;
}

export interface Milestone {
  id: number;
  project: number;
  title: string;
  stage: StageCode | "";
  stage_display: string;
  due_date: string;
  completed_on: string | null;
  notes: string;
  overdue: boolean;
  completed_late: boolean;
}

export interface ProgressReport {
  id: number;
  project: number;
  report_date: string;
  stage: StageCode;
  stage_display: string;
  physical_progress: number;
  summary: string;
  issues: string;
  recorded_by_name: string | null;
  created_at: string;
}

/* Status colours are reserved for status and always come with an icon and a
 * label, never colour alone. */
export const SCHEDULE_META: Record<ScheduleStatus, { label: string; icon: string; tone: string }> = {
  on_track: { label: "On track", icon: "bi-check-circle-fill", tone: "success" },
  at_risk: { label: "At risk", icon: "bi-exclamation-triangle-fill", tone: "warning" },
  delayed: { label: "Delayed", icon: "bi-x-octagon-fill", tone: "danger" },
  not_started: { label: "Not started", icon: "bi-circle", tone: "secondary" },
  not_reported: { label: "Not reported yet", icon: "bi-question-circle", tone: "secondary" },
  completed: { label: "Completed", icon: "bi-flag-fill", tone: "primary" },
};

/** Without any allocation or payment, 0% spent would say more than is known. */
export const hasBudget = (p: Pick<Project, "allocated" | "spent">) => Number(p.allocated) > 0 || Number(p.spent) > 0;

export function money(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value);
  if (Math.abs(n) >= 1_000_000) return `$${(n / 1_000_000).toLocaleString("en-US", { maximumFractionDigits: 2 })}M`;
  return `$${n.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
}

export function day(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB");
}

export function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
