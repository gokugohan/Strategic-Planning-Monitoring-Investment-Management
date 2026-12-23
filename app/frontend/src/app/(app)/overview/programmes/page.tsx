"use client";

/*
 * Government Programmes dashboard (TOR, dashboard 2): sector cards with annual
 * budget, execution rate and five-year trend, and below them the results chain
 * by sector: programmes, their indicators and their budget lines.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ProgrammeForm } from "@/components/programmes/ProgrammeForm";
import type { LinkKind } from "@/components/programmes/ResultsBranch";
import { SectorCard } from "@/components/programmes/SectorCard";
import { sectorKey, SectorSection } from "@/components/programmes/SectorSection";
import ExportButtons from "@/components/export/ExportButtons";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useCan } from "@/lib/permissions";
import { errorText, pct, usd, usdShort, type ProgrammeDashboard, type Sector } from "@/lib/programmes";

const fetchDashboard = (year: number | null) =>
  apiFetch<ProgrammeDashboard>(`/api/dashboard/programmes/${year ? `?year=${year}` : ""}`);

export default function ProgrammesPage() {
  const { t } = useI18n();
  const pageRef = useRef<HTMLDivElement>(null);
  const { can, scope, ownMinistry } = useCan();
  const [data, setData] = useState<ProgrammeDashboard | null>(null);
  const [year, setYear] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [open, setOpen] = useState<Set<string>>(new Set());
  const [creating, setCreating] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [linking, setLinking] = useState(false);

  useEffect(() => {
    let current = true; // false once another year has been chosen
    fetchDashboard(year)
      .then((d) => {
        if (!current) return;
        setData(d);
        setError("");
      })
      .catch((err) => {
        if (current) setError(errorText(err, t("Could not load the programmes.")));
      });
    return () => {
      current = false;
    };
  }, [year]);

  const reload = useCallback(async () => setData(await fetchDashboard(year)), [year]);

  const programmes = useMemo(
    () =>
      (data?.sectors ?? [])
        .flatMap((s) => s.programmes)
        .map((p) => ({ id: p.id, title: p.title }))
        .sort((a, b) => a.title.localeCompare(b.title)),
    [data],
  );

  const mayEdit = (resource: "program" | "indicator" | "budget_entry") => (ministry: number) => {
    const s = scope(resource, "edit");
    return s === "national" || (s === "ministry" && ministry === ownMinistry);
  };

  async function onSaved(message: string) {
    setCreating(false);
    setEditingId(null);
    setNotice(message);
    await reload().catch(() => setError(t("Saved, but the page could not be refreshed.")));
  }

  async function onLink(kind: LinkKind, id: number, programme: number | null) {
    setError("");
    setNotice("");
    try {
      await apiFetch(`/api/${kind}/${id}/`, { method: "PATCH", body: JSON.stringify({ program: programme }) });
      await reload();
      const title = programmes.find((p) => p.id === programme)?.title;
      setNotice(title ? t("Linked to “{title}”.", { title }) : t("Link removed."));
    } catch (err) {
      setError(errorText(err, t("Could not change the link.")));
    }
  }

  function toggle(key: string) {
    setOpen((o) => {
      const next = new Set(o);
      if (!next.delete(key)) next.add(key);
      return next;
    });
  }

  function openSector(sector: Sector) {
    const key = sectorKey(sector);
    setOpen((o) => new Set(o).add(key));
    requestAnimationFrame(() => {
      document.getElementById(key)?.scrollIntoView({ block: "start" });
      document.getElementById(`${key}-toggle`)?.focus({ preventScroll: true });
    });
  }

  if (!data)
    return error ? (
      <div className="alert alert-danger">{error}</div>
    ) : (
      <div className="text-secondary">{t("common.loading")}</div>
    );

  const { totals } = data;
  const tiles: [label: string, value: string, exact?: string][] = [
    [t("Programmes"), String(totals.programme_count)],
    [t("Budget {year}", { year: data.year }), usdShort(totals.budget), usd(totals.budget)],
    [t("Spent {year}", { year: data.year }), usdShort(totals.spent), usd(totals.spent)],
    [t("Execution rate"), pct(totals.execution_rate)],
    [t("Indicators with data"), t("c.of", { a: totals.with_data, b: totals.indicator_count })],
  ];

  return (
    <div ref={pageRef}>
      <div className="d-flex flex-wrap align-items-start justify-content-between gap-2 mb-3">
        <div>
          <h1 className="h3 fw-semibold mb-1">{t("nav.programmes")}</h1>
          <p className="text-secondary mb-0 small">
            {t("Budget, execution and results of government programmes by sector.")}
          </p>
        </div>
        <div className="d-flex flex-wrap align-items-center gap-2">
          <ExportButtons target={pageRef} title={`${t("nav.programmes")} ${year ?? data.year}`} />
          <label className="small text-secondary" htmlFor="programme-year">
            {t("Fiscal year")}
          </label>
          <select
            id="programme-year"
            className="form-select form-select-sm w-auto"
            value={year ?? data.year}
            onChange={(e) => setYear(Number(e.target.value))}
          >
            {data.years.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
          {can("program", "create") && (
            <button type="button" className="btn btn-primary btn-sm" onClick={() => setCreating((c) => !c)}>
              {creating ? t("common.cancel") : t("New programme")}
            </button>
          )}
        </div>
      </div>

      {!data.national && ownMinistry && (
        <p className="small text-secondary">
          <i className="bi bi-info-circle me-1" aria-hidden="true" />
          {t("Showing only your ministry's programmes, indicators and budget lines. Budget held by another ministry is not included.")}
        </p>
      )}
      {error && (
        <div className="alert alert-danger py-2 small" role="alert">
          {error}
        </div>
      )}
      {notice && (
        <div className="alert alert-success py-2 small" role="status">
          {notice}
        </div>
      )}
      {creating && <ProgrammeForm onSaved={onSaved} onCancel={() => setCreating(false)} />}

      <div className="row row-cols-2 row-cols-md-3 row-cols-xl-5 g-3 mb-4">
        {tiles.map(([label, value, exact]) => (
          <div key={label} className="col">
            <div className="card h-100">
              <div className="card-body py-3">
                <div className="small text-secondary">{t(label)}</div>
                <div className="fs-4 fw-semibold lh-sm" title={exact}>
                  {value}
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {data.sectors.length === 0 ? (
        <div className="alert alert-info">{t("No programmes, indicators or budget lines yet.")}</div>
      ) : (
        <>
          <div className="row row-cols-1 row-cols-md-2 row-cols-xl-3 g-3 mb-4">
            {data.sectors.map((s) => (
              <div key={sectorKey(s)} className="col">
                <SectorCard sector={s} year={data.year} onOpen={() => openSector(s)} />
              </div>
            ))}
          </div>

          <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
            <h2 className="h5 fw-semibold mb-0">{t("Results chain by sector")}</h2>
            {(can("indicator", "edit") || can("budget_entry", "edit")) && (
              <button
                type="button"
                className={`btn btn-sm ${linking ? "btn-secondary" : "btn-outline-secondary"}`}
                aria-pressed={linking}
                onClick={() => setLinking((l) => !l)}
              >
                <i className="bi bi-link-45deg me-1" aria-hidden="true" />
                {linking ? t("Done linking") : t("Edit programme links")}
              </button>
            )}
          </div>
          {data.sectors.map((s) => (
            <SectorSection
              key={sectorKey(s)}
              sector={s}
              year={data.year}
              isOpen={(key) => open.has(key)}
              toggle={toggle}
              editingId={editingId}
              setEditingId={setEditingId}
              mayEditProgramme={mayEdit("program")}
              onSaved={onSaved}
              links={{
                programmes,
                editing: linking,
                mayLinkIndicator: mayEdit("indicator"),
                mayLinkBudget: mayEdit("budget_entry"),
                onLink,
              }}
            />
          ))}
        </>
      )}
    </div>
  );
}
