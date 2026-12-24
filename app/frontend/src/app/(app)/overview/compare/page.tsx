"use client";

/* Two years side by side: budget and execution, and the result of each indicator. */

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { apiFetch, downloadFile } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { errorText, num, pct, usd } from "@/lib/programmes";
import { recordPath } from "@/lib/recordPath";

interface Side {
  value: string | null;
  period: string | null;
  older: boolean;
  target: string | null;
  target_year: number | null;
  achievement: number | null;
}
interface Change {
  difference: string | null;
  change_pct: number | null;
}
interface Comparison {
  years: [number, number];
  budget: ({ key: string; a: string | number | null; b: string | number | null } & Change)[];
  indicators: ({
    id: number;
    code: string;
    name: string;
    unit: string;
    ministry_name: string;
    direction: string;
    a: Side;
    b: Side;
    result: keyof typeof RESULT;
  } & Change)[];
}
interface Named {
  id: number;
  name: string;
}

const BUDGET: Record<string, string> = {
  allocated: "Allocated",
  committed: "Committed, not yet paid",
  spent: "c.spent",
  execution_rate: "Execution rate",
};
// Words and an icon beside the colour.
const RESULT = {
  better: ["Better", "bi-check-circle", "text-success"],
  worse: ["Worse", "bi-exclamation-triangle", "text-danger"],
  same: ["No change", "bi-dash", "text-secondary"],
  changed: ["Changed", "bi-arrow-left-right", "text-secondary"],
  no_data: ["No data to compare", "", "text-secondary"],
  mixed: ["Year against quarter: not judged", "", "text-secondary"],
  no_newer: ["No newer value", "", "text-secondary"],
} as const;
const FORMATS = ["xlsx", "csv", "pdf"];

const signed = (value: string, text: string) => (Number(value) > 0 ? `+${text}` : text);

export default function ComparePage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const query = params.toString();
  const [data, setData] = useState<Comparison | null>(null);
  const [years, setYears] = useState<number[]>([]);
  const [ministries, setMinistries] = useState<Named[]>([]);
  const [sectors, setSectors] = useState<Named[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    apiFetch<number[]>("/api/years/").then(setYears).catch(() => {});
    if (!user?.has_national_scope) return;
    apiFetch<{ results: Named[] }>("/api/ministries/?page_size=200").then((d) => setMinistries(d.results)).catch(() => {});
    apiFetch<{ results: Named[] }>("/api/sectors/?page_size=200").then((d) => setSectors(d.results)).catch(() => {});
  }, [user?.has_national_scope]);

  useEffect(() => {
    let current = true;
    setError("");
    apiFetch<Comparison>(`/api/compare-years/?${query}`)
      .then((d) => current && setData(d))
      .catch((err) => {
        if (!current) return;
        setData(null);
        setError(errorText(err, t("c.loadFailed")));
      });
    return () => {
      current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query]);

  // The address first: the table may still show the years chosen before.
  const a = Number(params.get("a")) || data?.years[0] || 0;
  const b = Number(params.get("b")) || data?.years[1] || 0;
  const [shownA, shownB] = data?.years ?? [a, b];
  const offered = [...new Set([...years, a, b])].filter(Boolean).sort((x, y) => y - x);

  function choose(changes: Record<string, string>) {
    const next = new URLSearchParams(query);
    if (a) next.set("a", String(a));
    if (b) next.set("b", String(b));
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    router.replace(`?${next}`, { scroll: false });
  }

  async function download(fmt: string) {
    setBusy(fmt);
    setError("");
    try {
      const next = new URLSearchParams(query);
      next.set("a", String(a));
      next.set("b", String(b));
      next.set("fmt", fmt);
      await downloadFile(`/api/compare-years/export/?${next}`, `${a}-${b}.${fmt}`);
    } catch {
      setError(t("The download failed. Check the filters and try again."));
    } finally {
      setBusy("");
    }
  }

  const yearSelect = (key: "a" | "b", label: string, value: number, other: number) => (
    <div className="col-6 col-md-auto">
      <label className="form-label small text-secondary mb-1" htmlFor={`compare-${key}`}>{label}</label>
      <select id={`compare-${key}`} className="form-select form-select-sm" value={value || ""} onChange={(e) => choose({ [key]: e.target.value })}>
        {offered.map((y) => <option key={y} value={y} disabled={y === other}>{y}</option>)}
      </select>
    </div>
  );
  const scopeSelect = (key: string, label: string, all: string, options: Named[]) => (
    <div className="col-12 col-md-4">
      <label className="form-label small text-secondary mb-1" htmlFor={`compare-${key}`}>{label}</label>
      <select id={`compare-${key}`} className="form-select form-select-sm" value={params.get(key) ?? ""} onChange={(e) => choose({ [key]: e.target.value })}>
        <option value="">{all}</option>
        {options.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
      </select>
    </div>
  );

  const amount = (key: string, value: string | number | null) =>
    value === null ? t("c.noData") : key === "execution_rate" ? pct(Number(value)) : usd(String(value));
  const side = (s: Side) =>
    s.value === null ? (
      <span className="text-secondary">{t("c.noData")}</span>
    ) : (
      <>
        <span className="fw-medium">{num(s.value)}</span>
        <span className="d-block text-secondary">
          {s.older ? t("value of {period}", { period: s.period ?? "" }) : s.period}
        </span>
      </>
    );
  const goal = (s: Side) => (
    <>
      {s.target === null ? "—" : `${num(s.target)}${s.target_year ? ` (${s.target_year})` : ""}`}
      <span className="d-block text-secondary">{pct(s.achievement)}</span>
    </>
  );

  return (
    <div>
      <div className="d-flex flex-wrap align-items-start justify-content-between gap-2 mb-3">
        <div>
          <h1 className="h3 fw-semibold mb-1">{t("Compare years")}</h1>
          <p className="text-secondary small mb-0">
            {t("Results at the end of each year against its target, and the budget of each fiscal year.")}
          </p>
        </div>
        <div className="d-flex align-items-center gap-2">
          <span className="small text-secondary">{t("c.download")}</span>
          <div className="btn-group" role="group" aria-label={t("c.download")}>
            {FORMATS.map((fmt) => (
              <button key={fmt} type="button" className="btn btn-sm btn-outline-secondary" disabled={!data || Boolean(busy)} onClick={() => download(fmt)}>
                {busy === fmt ? <span className="spinner-border spinner-border-sm" role="status" aria-label={t("Preparing")} /> : fmt.toUpperCase()}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="card mb-4">
        <div className="card-body row g-3 mx-0">
          {yearSelect("a", t("First year"), a, b)}
          {yearSelect("b", t("Second year"), b, a)}
          {user?.has_national_scope && scopeSelect("ministry", t("c.ministry"), t("c.allMinistries"), ministries)}
          {user?.has_national_scope && scopeSelect("sector", t("Sector"), t("c.allSectors"), sectors)}
        </div>
      </div>

      {error && !data && <LoadFailed text={error} />}
      {error && data && <div className="alert alert-danger" role="alert">{error}</div>}
      {!data && !error && <p className="text-secondary">{t("c.loading")}</p>}
      {data && (
        <>
          <section className="card mb-4">
            <div className="card-body pb-2">
              <h2 className="h5 mb-1">{t("Budget and execution")}</h2>
              <p className="small text-secondary mb-0">{t("Commitments and spending are those recorded up to today for each fiscal year.")}</p>
            </div>
            <div className="table-responsive" tabIndex={0} role="region" aria-label={t("Budget and execution")}>
              <table className="table align-middle mb-0">
                <thead>
                  <tr>
                    <th scope="col"><span className="visually-hidden">{t("Item")}</span></th>
                    <th scope="col" className="text-end">{shownA}</th>
                    <th scope="col" className="text-end">{shownB}</th>
                    <th scope="col" className="text-end">{t("Difference")}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.budget.map((row) => (
                    <tr key={row.key}>
                      <th scope="row" className="fw-normal">{t(BUDGET[row.key])}</th>
                      <td className="text-end text-nowrap">{amount(row.key, row.a)}</td>
                      <td className="text-end text-nowrap">{amount(row.key, row.b)}</td>
                      <td className="text-end text-nowrap">
                        {row.difference === null
                          ? "—"
                          : signed(
                              row.difference,
                              row.key === "execution_rate"
                                ? t("{n} points", { n: num(row.difference) })
                                : usd(row.difference),
                            )}
                        {row.change_pct !== null && (
                          <span className="d-block small text-secondary">{signed(String(row.change_pct), `${row.change_pct}%`)}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card">
            <div className="card-body pb-2">
              <h2 className="h5 mb-1">{t("Results by indicator")}</h2>
              <p className="small text-secondary mb-0">
                {t("Better or worse follows the direction set for the indicator: for some, lower is better.")}
              </p>
            </div>
            {data.indicators.length === 0 ? (
              <p className="card-body small text-secondary mb-0">{t("No indicators to compare.")}</p>
            ) : (
              <div className="table-responsive" tabIndex={0} role="region" aria-label={t("Results by indicator")}>
                <table className="table align-middle small mb-0">
                  <thead>
                    <tr>
                      <th scope="col">{t("Indicator")}</th>
                      <th scope="col" className="text-end">{shownA}</th>
                      <th scope="col" className="text-end">{shownB}</th>
                      <th scope="col" className="text-end">{t("Difference")}</th>
                      <th scope="col" className="text-end">{t("Target and achievement {year}", { year: shownA })}</th>
                      <th scope="col" className="text-end">{t("Target and achievement {year}", { year: shownB })}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.indicators.map((i) => {
                      const [word, icon, tone] = RESULT[i.result];
                      return (
                        <tr key={i.id}>
                          <th scope="row" className="fw-normal" style={{ minWidth: 180 }}>
                            <Link href={recordPath("/planning/indicators", i.id, i.name)}>{i.name}</Link>
                            <span className="d-block text-secondary">
                              {i.unit}
                              {i.direction === "decrease" && ` · ${t("lower is better")}`}
                            </span>
                          </th>
                          <td className="text-end text-nowrap">{side(i.a)}</td>
                          <td className="text-end text-nowrap">{side(i.b)}</td>
                          <td className="text-end text-nowrap">
                            {i.difference !== null && (
                              <span className="d-block fw-medium">
                                {signed(i.difference, num(i.difference))}
                                {i.change_pct !== null && ` (${signed(String(i.change_pct), `${i.change_pct}%`)})`}
                              </span>
                            )}
                            <span className={tone}>
                              {icon && <i className={`bi ${icon} me-1`} aria-hidden="true" />}
                              {t(word)}
                            </span>
                          </td>
                          <td className="text-end text-nowrap">{goal(i.a)}</td>
                          <td className="text-end text-nowrap">{goal(i.b)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
