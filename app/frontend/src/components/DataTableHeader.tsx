import React from "react";
import { useI18n } from "@/lib/i18n";

export interface DataTableHeaderProps {
  pageSize: number | "all";
  onPageSizeChange: (size: number | "all") => void;
  search: string;
  onSearchChange: (search: string) => void;
  children?: React.ReactNode;
}

export function DataTableHeader({
  pageSize,
  onPageSizeChange,
  search,
  onSearchChange,
  children,
}: DataTableHeaderProps) {
  const { t } = useI18n();

  return (
    <div className="d-flex flex-column flex-md-row justify-content-between align-items-md-center mb-3">
      <div className="d-flex align-items-center mb-2 mb-md-0">
        <span className="me-2 text-secondary small">{t("table.show")}</span>
        <select
          aria-label={`${t("table.show")} ${t("table.entries")}`}
          className="form-select form-select-sm d-inline-block w-auto"
          value={pageSize}
          onChange={(e) =>
            onPageSizeChange(e.target.value === "all" ? "all" : Number(e.target.value))
          }
        >
          <option value={10}>10</option>
          <option value={15}>15</option>
          <option value={25}>25</option>
          <option value={50}>50</option>
          <option value={75}>75</option>
          <option value={100}>100</option>
          <option value="all">{t("table.all")}</option>
        </select>
        <span className="ms-2 text-secondary small">{t("table.entries")}</span>
      </div>
      
      <div className="d-flex flex-column flex-md-row align-items-md-center gap-2">
        {children}
        <div className="d-flex align-items-center">
          <span className="me-2 text-secondary small">{t("table.search")}</span>
          <input
            type="search"
            aria-label={t("table.search").replace(/:$/, "")}
            className="form-control form-control-sm"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
          />
        </div>
      </div>
    </div>
  );
}
