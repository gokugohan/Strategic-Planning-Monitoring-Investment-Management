import { STATUS_META } from "@/lib/programmes";
import { useI18n } from "@/lib/i18n";

export function StatusBadge({ status, label }: { status: string; label: string }) {
  const { t } = useI18n();
  const { tone, icon } = STATUS_META[status] ?? STATUS_META.draft;
  return (
    <span className={`badge rounded-pill text-${tone}-emphasis bg-${tone}-subtle border border-${tone}-subtle`}>
      <i className={`bi ${icon} me-1`} aria-hidden="true" />
      {t(label)}
    </span>
  );
}
