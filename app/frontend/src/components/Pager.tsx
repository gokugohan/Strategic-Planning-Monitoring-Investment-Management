"use client";

import { useI18n } from "@/lib/i18n";

/** "Showing 1–50 of 320" with previous and next. */
export function Pager({
  page,
  pageSize,
  total,
  onPage,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (page: number) => void;
}) {
  const { t } = useI18n();
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (!total) return null;
  return (
    <nav className="d-flex flex-wrap align-items-center justify-content-between gap-2" aria-label={t("c.pages")}>
      <span className="small text-secondary" aria-live="polite">
        {t("c.range", { from: (page - 1) * pageSize + 1, to: Math.min(page * pageSize, total), total })}
      </span>
      {pages > 1 && (
        <span className="d-flex align-items-center gap-2">
          <button
            type="button"
            className="btn btn-sm btn-outline-secondary"
            disabled={page <= 1}
            onClick={() => onPage(page - 1)}
          >
            {t("c.previous")}
          </button>
          <span className="small">{t("c.of", { a: page, b: pages })}</span>
          <button
            type="button"
            className="btn btn-sm btn-outline-secondary"
            disabled={page >= pages}
            onClick={() => onPage(page + 1)}
          >
            {t("c.next")}
          </button>
        </span>
      )}
    </nav>
  );
}
