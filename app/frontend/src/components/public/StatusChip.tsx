"use client";

import { STATUS_STYLE, usePublicText, type Status } from "@/lib/publicText";

/** Status as icon + label; the colour is on the icon only, text keeps the text colour.
 * Without a target or data there is nothing to judge, so it is only a quiet remark. */
export function StatusChip({ status }: { status: Status }) {
  const t = usePublicText();
  if (status === "no_target" || status === "no_data") return <span className="small text-secondary">{t(`status.${status}`)}</span>;
  const style = STATUS_STYLE[status];
  return (
    <span className="d-inline-flex align-items-center gap-1 small fw-medium text-nowrap">
      <i className={`bi ${style.icon}`} style={{ color: style.color }} aria-hidden="true" />
      {t(`status.${status}`)}
    </span>
  );
}
