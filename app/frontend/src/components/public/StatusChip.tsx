"use client";

import { STATUS_STYLE, usePublicText, type Status } from "@/lib/publicText";

/** Status as icon + label; the colour is on the icon only, text keeps the text colour. */
export function StatusChip({ status }: { status: Status }) {
  const t = usePublicText();
  const style = STATUS_STYLE[status];
  return (
    <span className="d-inline-flex align-items-center gap-1 small fw-medium text-nowrap">
      <i className={`bi ${style.icon}`} style={{ color: style.color }} aria-hidden="true" />
      {t(`status.${status}`)}
    </span>
  );
}
