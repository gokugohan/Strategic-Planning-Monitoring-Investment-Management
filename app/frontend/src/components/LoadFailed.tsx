"use client";

import { useI18n } from "@/lib/i18n";

/** Says that something could not be loaded, which is not the same as empty. */
export function LoadFailed({
  text,
  onRetry = () => window.location.reload(),
  className = "",
}: {
  text?: string;
  /** Loads the page again when left out. */
  onRetry?: () => void;
  className?: string;
}) {
  const { t } = useI18n();
  return (
    <div
      className={`alert alert-danger d-flex flex-wrap align-items-center justify-content-between gap-2 ${className}`}
      role="alert"
    >
      <span>{text || t("c.loadFailed")}</span>
      <button type="button" className="btn btn-sm btn-outline-danger" onClick={onRetry}>
        <i className="bi bi-arrow-clockwise me-1" aria-hidden />
        {t("c.tryAgain")}
      </button>
    </div>
  );
}
