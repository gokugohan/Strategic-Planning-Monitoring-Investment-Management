"use client";

import { SCHEDULE_META, STAGES, type Schedule } from "@/lib/projects";
import { useI18n } from "@/lib/i18n";

export function ScheduleBadge({ schedule }: { schedule: Schedule }) {
  const { t } = useI18n();
  const meta = SCHEDULE_META[schedule.status];
  const detail =
    schedule.status === "delayed" && schedule.days_late > 0
      ? ` · ${t("{n} days", { n: schedule.days_late })}`
      : "";
  return (
    <span className={`badge rounded-pill text-${meta.tone}-emphasis bg-${meta.tone}-subtle border border-${meta.tone}-subtle`}>
      <i className={`bi ${meta.icon} me-1`} aria-hidden="true" />
      {t(meta.label)}
      {detail}
    </span>
  );
}

/** A labelled bar; the number is always printed, so the bar is never the only cue. */
export function ProgressBar({
  label,
  value,
  marker,
  markerLabel,
}: {
  label: string;
  value: number | null;
  marker?: number | null;
  markerLabel?: string;
}) {
  const pct = value === null ? 0 : Math.max(0, Math.min(100, value));
  return (
    <div className="mb-1">
      <div className="d-flex justify-content-between small">
        <span className="text-secondary">{label}</span>
        <span className="fw-medium">{value === null ? "—" : `${Math.round(value * 10) / 10}%`}</span>
      </div>
      <div
        className="position-relative"
        role="progressbar"
        aria-label={label}
        aria-valuenow={value ?? undefined}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className="progress" style={{ height: 6 }}>
          <div className="progress-bar" style={{ width: `${pct}%` }} />
        </div>
        {marker !== null && marker !== undefined && (
          <span
            className="position-absolute top-50 translate-middle"
            style={{
              left: `${Math.max(0, Math.min(100, marker))}%`,
              width: 2,
              height: 12,
              background: "var(--bs-emphasis-color)",
            }}
            title={markerLabel}
          />
        )}
      </div>
    </div>
  );
}

/** The six implementation stages, with the current one marked. */
export function StageStepper({ stage, compact = false }: { stage: string; compact?: boolean }) {
  const { t } = useI18n();
  const current = STAGES.findIndex((s) => s.code === stage);
  if (compact) {
    return (
      <span className="small">
        {current >= 0 ? STAGES[current].label : t("Not started")}
        <span className="text-secondary"> {current >= 0 ? `${current + 1}/6` : ""}</span>
      </span>
    );
  }
  return (
    <ol className="list-unstyled d-flex flex-wrap gap-1 mb-0" aria-label={t("Implementation stage")}>
      {STAGES.map((s, i) => {
        const state = i < current ? "done" : i === current ? "current" : "todo";
        return (
          <li
            key={s.code}
            aria-current={state === "current" ? "step" : undefined}
            className={`flex-fill text-center small py-1 px-2 rounded border ${
              state === "current"
                ? "text-bg-primary border-primary fw-semibold"
                : state === "done"
                  ? "bg-primary-subtle text-primary-emphasis border-primary-subtle"
                  : "text-secondary"
            }`}
          >
            {state === "done" && <i className="bi bi-check2 me-1" aria-hidden="true" />}
            {t(s.label)}
          </li>
        );
      })}
    </ol>
  );
}
