"use client";

/*
 * Data review: indicator values entered by others wait here until someone with
 * the "Review of indicator values" permission approves or returns them.
 */

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { Pager } from "@/components/Pager";
import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useCan } from "@/lib/permissions";
import { errorText, num } from "@/lib/programmes";
import { recordPath } from "@/lib/recordPath";

interface Waiting {
  id: number;
  indicator: number;
  indicator_code: string;
  indicator_name: string;
  unit: string;
  ministry_name: string;
  period_year: number;
  period_quarter: number | null;
  dimension: string;
  category: string;
  value: string;
  previous_value: string | null;
  previous_year: number | null;
  previous_quarter: number | null;
  submitted_by_name: string | null;
  updated_at: string;
}

const PAGE_SIZE = 50;
const period = (year: number, quarter: number | null) => `${year}${quarter ? ` Q${quarter}` : ""}`;

export default function DataReviewPage() {
  const { t } = useI18n();
  const allowed = useCan().can("indicator_review", "edit");
  const [rows, setRows] = useState<Waiting[] | null>(null);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [chosen, setChosen] = useState<Set<number>>(new Set());
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [listError, setListError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async (wanted: number) => {
    setListError("");
    try {
      const data = await apiFetch<Paginated<Waiting>>(
        `/api/indicator-values/to-review/?page=${wanted}&page_size=${PAGE_SIZE}`,
      );
      setRows(data.results);
      setTotal(data.count);
      setPage(wanted);
      setChosen(new Set());
    } catch (err) {
      setRows(null);
      setListError(errorText(err, t("The list could not be loaded.")));
    }
  }, [t]);

  useEffect(() => {
    if (allowed) load(1);
  }, [allowed, load]);

  function toggle(id: number) {
    setChosen((now) => {
      const next = new Set(now);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  }

  async function decide(decision: "approve" | "return") {
    if (!rows) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const items = rows.filter((r) => chosen.has(r.id)).map((r) => ({ id: r.id, value: r.value }));
      await apiFetch("/api/indicator-values/review/", {
        method: "POST",
        body: JSON.stringify({ items, decision, comment: comment.trim() }),
      });
      setComment("");
      setNotice(
        decision === "approve"
          ? t("Approved: {n}. These values now count in dashboards and reports.", { n: items.length })
          : t("Returned: {n}. The people who entered them have been told.", { n: items.length }),
      );
      await load(1);
    } catch (err) {
      setError(errorText(err, t("The decision could not be saved.")));
    } finally {
      setBusy(false);
    }
  }

  if (!allowed) {
    return (
      <>
        <h1 className="h3 fw-semibold mb-3">{t("Data review")}</h1>
        <div className="alert alert-secondary">{t("Your role does not review indicator values.")}</div>
      </>
    );
  }

  const all = !!rows?.length && chosen.size === rows.length;
  return (
    <div>
      <h1 className="h3 fw-semibold mb-1">{t("Data review")}</h1>
      <p className="text-secondary small mb-4">
        {t("New and corrected indicator values count in dashboards and reports after you approve them. You cannot review what you entered yourself.")}
      </p>
      {error && <div className="alert alert-danger py-2" role="alert">{error}</div>}
      {notice && <div className="alert alert-success py-2" role="status">{notice}</div>}

      <div className="card">
        {listError ? (
          <div className="card-body"><LoadFailed className="mb-0" text={listError} onRetry={() => load(1)} /></div>
        ) : rows === null ? (
          <div className="card-body text-secondary small">{t("Loading…")}</div>
        ) : rows.length === 0 ? (
          <div className="card-body text-secondary small">{t("Nothing is waiting for your review.")}</div>
        ) : (
          <>
            <div className="table-responsive">
              <table className="table align-middle mb-0">
                <thead>
                  <tr>
                    <th scope="col">
                      <input
                        type="checkbox"
                        className="form-check-input"
                        aria-label={t("Select all")}
                        checked={all}
                        onChange={() => setChosen(all ? new Set() : new Set(rows.map((r) => r.id)))}
                      />
                    </th>
                    <th scope="col">{t("Indicator")}</th>
                    <th scope="col">{t("Period")}</th>
                    <th scope="col">{t("Disaggregation")}</th>
                    <th scope="col" className="text-end">{t("New value")}</th>
                    <th scope="col" className="text-end">{t("Last approved")}</th>
                    <th scope="col">{t("Entered by")}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.id} className={chosen.has(r.id) ? "table-active" : undefined}>
                      <td>
                        <input
                          type="checkbox"
                          className="form-check-input"
                          aria-label={`${r.indicator_code} ${period(r.period_year, r.period_quarter)}`}
                          checked={chosen.has(r.id)}
                          onChange={() => toggle(r.id)}
                        />
                      </td>
                      <td>
                        <Link href={recordPath("/planning/indicators", r.indicator, r.indicator_name)}>{r.indicator_name}</Link>
                        <span className="d-block small text-secondary">
                          {r.indicator_code} · {r.ministry_name}
                        </span>
                      </td>
                      <td className="text-nowrap">{period(r.period_year, r.period_quarter)}</td>
                      <td className="text-secondary">{r.dimension ? `${r.dimension}: ${r.category}` : t("Total")}</td>
                      <td className="text-end fw-semibold">
                        {num(r.value)} <span className="small fw-normal text-secondary">{r.unit}</span>
                      </td>
                      <td className="text-end text-secondary">
                        {num(r.previous_value)}
                        {r.previous_year !== null && (
                          <span className="d-block small">{period(r.previous_year, r.previous_quarter)}</span>
                        )}
                      </td>
                      <td className="small text-secondary">
                        {r.submitted_by_name ?? "—"}
                        <span className="d-block text-nowrap">{new Date(r.updated_at).toLocaleDateString("en-GB")}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="card-footer">
              <Pager page={page} pageSize={PAGE_SIZE} total={total} onPage={load} />
              <div className="mt-3">
                <label className="form-label small fw-semibold" htmlFor="review-comment">
                  {t("Comment (needed to return values)")}
                </label>
                <textarea
                  id="review-comment"
                  className="form-control"
                  rows={2}
                  maxLength={500}
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                />
              </div>
              <div className="d-flex flex-wrap align-items-center gap-2 mt-3">
                <button type="button" className="btn btn-primary" disabled={busy || !chosen.size} onClick={() => decide("approve")}>
                  {t("Approve")}
                </button>
                <button
                  type="button"
                  className="btn btn-outline-secondary"
                  disabled={busy || !chosen.size || !comment.trim()}
                  onClick={() => decide("return")}
                >
                  {t("Return for correction")}
                </button>
                <span className="small text-secondary" aria-live="polite">{t("Selected: {n}", { n: chosen.size })}</span>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
