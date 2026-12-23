"use client";

import { STATUS_STYLE, usePublicText, type Status } from "@/lib/publicText";

/** Achievement toward the target, with a tick where the pace says it should be by now. */
export function AchievementBar({ achievement, expected, status }: { achievement: number | null; expected: number | null; status: Status }) {
  const t = usePublicText();
  if (achievement === null) return null;
  const width = Math.max(0, Math.min(100, achievement));
  return (
    <div>
      <div className="position-relative rounded-pill bg-body-secondary" style={{ height: 8 }}>
        <div
          className="position-absolute top-0 start-0 h-100 rounded-pill"
          style={{ width: `${width}%`, background: STATUS_STYLE[status].color, minWidth: width > 0 ? 8 : 0 }}
        />
        {expected !== null && expected < 100 && (
          <div
            className="position-absolute"
            title={`${t("expected")}: ${expected}%`}
            style={{ left: `calc(${expected}% - 1px)`, top: -3, bottom: -3, width: 2, background: "var(--bs-emphasis-color)" }}
          />
        )}
      </div>
      <div className="d-flex justify-content-between small text-secondary mt-1">
        <span>
          <span className="fw-semibold text-body">{achievement}%</span> {t("ofTarget")}
        </span>
        {expected !== null && expected < 100 && (
          <span>
            {t("expected")}: {expected}%
          </span>
        )}
      </div>
    </div>
  );
}
