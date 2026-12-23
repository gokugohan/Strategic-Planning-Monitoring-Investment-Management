"use client";

import { useState } from "react";

import { downloadFile } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

/** The programme report PDF (results chain, budget, indicator sheets) for a year. */
export function ProgrammeReportButton({ id, year }: { id: number; year: number }) {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function run() {
    setBusy(true);
    setFailed(false);
    try {
      await downloadFile(`/api/reports/programmes/${id}/?year=${year}`, `programme-report-${year}.pdf`);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <button
      type="button"
      className={`btn btn-sm ${failed ? "btn-outline-danger" : "btn-outline-secondary"}`}
      onClick={run}
      disabled={busy}
      title={failed ? t("The report could not be made. Try again.") : t("Programme report for {year}, with its indicator sheets", { year })}
    >
      {busy ? (
        <span className="spinner-border spinner-border-sm me-1" role="status" aria-label={t("Preparing")} />
      ) : (
        <i className="bi bi-file-earmark-pdf me-1" aria-hidden="true" />
      )}
      {failed ? t("Retry report") : t("Report")}
    </button>
  );
}
