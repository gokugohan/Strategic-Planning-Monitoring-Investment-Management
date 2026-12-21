import { STATUS_META } from "@/lib/programmes";

export function StatusBadge({ status, label }: { status: string; label: string }) {
  const { tone, icon } = STATUS_META[status] ?? STATUS_META.draft;
  return (
    <span className={`badge rounded-pill text-${tone}-emphasis bg-${tone}-subtle border border-${tone}-subtle`}>
      <i className={`bi ${icon} me-1`} aria-hidden="true" />
      {label}
    </span>
  );
}
