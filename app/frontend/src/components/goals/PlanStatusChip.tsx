import { PLAN_STATUS } from "@/lib/goals";

export function PlanStatusChip({ status, label }: { status: string; label: string }) {
  const style = PLAN_STATUS[status] ?? PLAN_STATUS.draft;
  return (
    <span className="d-inline-flex align-items-center gap-1 fw-medium text-nowrap">
      <i className={`bi ${style.icon}`} style={{ color: style.color }} aria-hidden="true" />
      {label}
    </span>
  );
}
