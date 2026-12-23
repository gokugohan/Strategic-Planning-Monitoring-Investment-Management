import { PLAN_STATUS } from "@/lib/goals";
import { useI18n } from "@/lib/i18n";

export function PlanStatusChip({ status, label }: { status: string; label: string }) {
  const { t } = useI18n();
  const style = PLAN_STATUS[status] ?? PLAN_STATUS.draft;
  return (
    <span className="d-inline-flex align-items-center gap-1 fw-medium text-nowrap">
      <i className={`bi ${style.icon}`} style={{ color: style.color }} aria-hidden="true" />
      {t(label)}
    </span>
  );
}
