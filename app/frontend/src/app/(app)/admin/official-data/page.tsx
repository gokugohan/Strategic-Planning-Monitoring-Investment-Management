"use client";

import { useEffect, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { Confirm } from "@/components/Modal";
import { SortTh, useSorted } from "@/components/SortTh";
import { apiFetch } from "@/lib/api";
import type { DimensionCode } from "@/lib/crossCutting";
import { useI18n } from "@/lib/i18n";
import { errorText, num, usd } from "@/lib/programmes";
import { SOURCE_STATUS, sourceAddress, sourceDate, type Source as Document } from "@/lib/references";

type Section = "goals" | "indicators" | "budget" | "projects";
type State = "loaded" | "changed" | "taken" | "absent";

interface Source extends Document {
  sha256: string;
  used_for: string;
}
interface Institution {
  code: string;
  name: string;
  original_name: string;
  number: string;
}
interface Value {
  year: number;
  value: string;
  source: string;
  locator: string;
  preliminary: boolean;
}
interface Breakdown {
  dimension: DimensionCode;
  year: number;
  source: string;
  locator: string;
  url: string;
  values: Record<string, string>;
}
interface Goal {
  code: string;
  title: string;
  description: string;
  institution: string;
  source: string;
  page: number;
  chapters: {
    code: string;
    title: string;
    institution: string;
    page: number;
    target_year: number;
    earlier: number;
    targets: { text: string; page: number }[];
  }[];
}
interface Indicator {
  code: string;
  name: string;
  unit: string;
  description: string;
  institution: string;
  baseline: { year: number; value: string };
  target: { year: number; value: string; source: string; locator: string } | null;
  source: string;
  locator: string;
  url: string;
  note: string;
  values: Value[];
  breakdowns?: Breakdown[];
}
interface Budget {
  institution: string;
  year: number;
  initial: number;
  final: number;
  spent: number;
  until: string;
  source: string;
  page: number;
}
interface Project {
  code: string;
  title: string;
  original_title: string;
  institution: string;
  municipality: string | null;
  signed: string;
  contractor: string;
  value: number;
  paid: number;
  balance: number;
  source: string;
  page: number;
}
interface Answer {
  data: {
    retrieved: string;
    sources: Source[];
    institutions: Institution[];
    goals: Goal[];
    indicators: Indicator[];
    budget: Budget[];
    projects: Project[];
  };
  status: Record<Section, Record<string, State>>;
  /** Official indicators on the public page. */
  public: number;
  result?: { added?: Record<string, number>; published?: number; withdrawn?: number; removed?: Record<string, number>; kept?: Record<string, number> };
}

const YEARS = [2023, 2024, 2025, 2026];

const STATE: Record<State, [label: string, tone: string]> = {
  loaded: ["In the system", "success"],
  changed: ["Changed by a person since", "info"],
  taken: ["The system has its own record", "warning"],
  absent: ["Not in the system", "secondary"],
};

// What each part becomes, and the page where it is then found.
const PARTS: { id: Section; title: string; becomes: string; href: string; place: string }[] = [
  {
    id: "goals",
    title: "Strategic goals",
    becomes: "Each part of the Strategic Development Plan as a goal, its chapters as outcomes and its targets as objectives. The indicators are linked to the goals by subject.",
    href: "/planning/strategy",
    place: "Strategic Planning",
  },
  {
    id: "indicators",
    title: "Indicators",
    becomes: "Each indicator with its starting value of 2022, the target for 2030 where there is one, one value for each year, and values by sex, disability and municipality where they are published.",
    href: "/planning/indicators",
    place: "Indicators",
  },
  {
    id: "budget",
    title: "Budget by institution",
    becomes: "For each institution and year: a budget ceiling, one allocation of the same amount, and one expenditure with what was spent.",
    href: "/budget",
    place: "Budget",
  },
  {
    id: "projects",
    title: "Projects",
    becomes: "Each contract as an approved project, with contractor, dates and payments in its description. The progress of the works is not published, so it stays empty.",
    href: "/implementation/projects",
    place: "Projects",
  },
];

const GAPS = [
  "Every chapter shows the targets of its last stage. For some chapters that stage was 2015 or 2020. Earlier targets are only counted here, not loaded.",
  "The plan does not say how far each target has come, so the goals start as drafts. The lead institution was chosen by subject and should be checked.",
  "In August 2025 the Government announced a review of the plan, towards a new one for 2026 to 2035. No approved text was found.",
  "The final State Accounts of 2025 are not published yet. The figures of 2025 come from the report of the fourth quarter.",
  "The spending of 2026 covers January to June only.",
  "The budget covers the ministries and the Infrastructure Fund. Autonomous agencies, municipalities, the National Parliament and the courts are not included.",
  "Most indicators have no value for 2026 yet. Some end in 2023 or 2024.",
  "Figures by municipality exist only from the census of 2022 and its projections. Newer ones for schools or health by municipality were not found in these documents.",
  "The disability report puts some numbers of people beside the wrong municipality in table 3.11. Only its percentages are used; they agree with the numbers in its annex.",
  "Child stunting has no published value after 2020, so it is left out.",
  "The documents do not name the ministry that is responsible for each contract. It was chosen by subject and should be checked.",
  "The contracts have no budget line of their own, because the budget is published by institution. The dashboard therefore counts them as approved but not yet funded.",
  "The municipality of a project is given only where its title makes it clear.",
  "The documents of the Ministry of Finance were read from the copies kept by La'o Hamutuk, an independent institute in Dili.",
];

/** Adds up; ``entries`` counts only lines of this page, not what was made from them. */
const total = (counts: Record<string, number> = {}, entries = false) =>
  Object.entries(counts).reduce((n, [name, k]) => (entries && !PARTS.some((p) => p.id === name) ? n : n + k), 0);

export default function OfficialDataPage() {
  const { t } = useI18n();
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [failed, setFailed] = useState(false);
  const [asking, setAsking] = useState<{ action: "load" | "purge"; sections: Section[] } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState<{ action: "load" | "purge"; changed: number; kept: number } | null>(null);
  const [year, setYear] = useState(2025);
  const [publishing, setPublishing] = useState<boolean | null>(null);
  const [shown, setShown] = useState<{ public: boolean; n: number } | null>(null);

  function read() {
    setFailed(false);
    apiFetch<Answer>("/api/admin/official-data/").then(setAnswer, () => setFailed(true));
  }
  useEffect(read, []);

  async function run() {
    if (!asking) return;
    setBusy(true);
    setError("");
    try {
      const next = await apiFetch<Answer>(`/api/admin/official-data/${asking.action}/`, {
        method: "POST",
        body: JSON.stringify({ sections: asking.sections }),
      });
      setAnswer(next);
      setDone({
        action: asking.action,
        changed: total(next.result?.added ?? next.result?.removed, true),
        kept: total(next.result?.kept),
      });
      setAsking(null);
    } catch (e) {
      setError(errorText(e, t("c.failed")));
    } finally {
      setBusy(false);
    }
  }

  async function publish() {
    if (publishing === null) return;
    setBusy(true);
    setError("");
    try {
      const next = await apiFetch<Answer>("/api/admin/official-data/publish/", {
        method: "POST",
        body: JSON.stringify({ public: publishing }),
      });
      setAnswer(next);
      setShown({ public: publishing, n: next.result?.published ?? next.result?.withdrawn ?? 0 });
      setPublishing(null);
    } catch (e) {
      setError(errorText(e, t("c.failed")));
    } finally {
      setBusy(false);
    }
  }

  function start(action: "load" | "purge", sections: Section[]) {
    setError("");
    setDone(null);
    setAsking({ action, sections });
  }

  if (failed) return <LoadFailed onRetry={read} />;
  if (!answer) return <p className="text-secondary">{t("c.loading")}</p>;

  const { data, status } = answer;
  const source = (id: string) => data.sources.find((s) => s.id === id)!;
  const institution = (code: string) => data.institutions.find((i) => i.code === code)?.name ?? code;
  const count = (section: Section, ...states: State[]) =>
    Object.values(status[section]).filter((s) => states.includes(s)).length;
  const all = PARTS.map((p) => p.id);
  const sum = (...states: State[]) => all.reduce((n, s) => n + count(s, ...states), 0);

  const buttons = (sections: Section[], small = false) => {
    const absent = sections.reduce((n, s) => n + count(s, "absent"), 0);
    const present = sections.reduce((n, s) => n + count(s, "loaded", "changed"), 0);
    const size = small ? "btn-sm" : "";
    return (
      <div className="d-flex flex-wrap gap-2">
        <button
          type="button"
          className={`btn ${size} ${small ? "btn-outline-primary" : "btn-primary"}`}
          disabled={!absent || busy}
          onClick={() => start("load", sections)}
        >
          <i className="bi bi-database-add me-1" aria-hidden />
          {t(small ? "Load this part" : "Load everything into the system")}
        </button>
        <button
          type="button"
          className={`btn ${size} btn-outline-danger`}
          disabled={!present || busy}
          onClick={() => start("purge", sections)}
        >
          <i className="bi bi-database-dash me-1" aria-hidden />
          {t(small ? "Remove this part" : "Remove everything that was loaded")}
        </button>
      </div>
    );
  };

  return (
    <div>
      <h1 className="h3 mb-1">{t("Official data")}</h1>
      <p className="text-secondary">
        {t("Published figures of Timor-Leste for 2023 to 2026. Check here where each figure comes from, then load it into the system.")}
      </p>

      {done && (
        <div className="alert alert-success" role="status">
          {t(done.action === "load" ? "{n} entries were loaded." : "{n} entries were removed.", { n: done.changed })}{" "}
          {done.kept > 0 &&
            t(
              done.action === "load"
                ? "{n} were left out, because they are already in the system."
                : "{n} were kept, because people changed them or other records use them.",
              { n: done.kept },
            )}
        </div>
      )}

      <section className="card mb-4">
        <div className="card-body">
          <div className="d-flex flex-wrap justify-content-between align-items-center gap-3">
            <div>
              <h2 className="h5 mb-1">
                {t("{n} of {total} entries are in the system", { n: sum("loaded", "changed"), total: sum("loaded", "changed", "taken", "absent") })}
              </h2>
              <p className="small text-secondary mb-0">{t("Collected on {date}", { date: sourceDate(data.retrieved) })}</p>
            </div>
            {buttons(all)}
          </div>
          {sum("taken") > 0 && (
            <div className="alert alert-warning mt-3 mb-0">
              {t("{n} entries cannot be loaded, because the system already has its own record for them, for example from the demonstration data. Those records are never overwritten.", { n: sum("taken") })}
            </div>
          )}
        </div>
      </section>

      <section className="card mb-4">
        <div className="card-body d-flex flex-wrap justify-content-between align-items-center gap-3">
          <div>
            <h2 className="h5 mb-1">{t("Public page")}</h2>
            <p className="small text-secondary mb-0">
              {t("{n} of the official indicators are shown to everybody, without signing in.", { n: answer.public })}{" "}
              {t("Projects are published one by one, on the page of the project: one person writes the text and another publishes it.")}
            </p>
            {shown && (
              <p className="small text-success-emphasis mb-0 mt-2" role="status">
                {t(shown.public ? "{n} indicators were published." : "{n} indicators were taken off the public page.", { n: shown.n })}
              </p>
            )}
          </div>
          <div className="d-flex flex-wrap gap-2">
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy || answer.public >= count("indicators", "loaded")}
              onClick={() => { setError(""); setPublishing(true); }}
            >
              <i className="bi bi-globe me-1" aria-hidden />
              {t("Show the indicators to the public")}
            </button>
            <button
              type="button"
              className="btn btn-outline-secondary"
              disabled={busy || !answer.public}
              onClick={() => { setError(""); setPublishing(false); }}
            >
              {t("Take them off")}
            </button>
            <a className="btn btn-outline-secondary" href="/public">{t("Open the public page")}</a>
          </div>
        </div>
      </section>

      <section className="card mb-4">
        <div className="card-body pb-0">
          <h2 className="h5">{t("How the data is organised")}</h2>
        </div>
        <div className="table-responsive" tabIndex={0} role="region" aria-label={t("How the data is organised")}>
          <table className="table align-middle mb-0">
            <thead>
              <tr>
                <th>{t("Part")}</th>
                <th>{t("What it becomes in the system")}</th>
                <th>{t("Where to find it")}</th>
                <th className="text-end">{t("In the system")}</th>
                <th>{t("c.actions")}</th>
              </tr>
            </thead>
            <tbody>
              {PARTS.map((p) => (
                <tr key={p.id}>
                  <td>
                    <a href={`#${p.id}`}>{t(p.title)}</a>
                  </td>
                  <td className="small" style={{ minWidth: "16rem" }}>{t(p.becomes)}</td>
                  <td>
                    <a href={p.href}>{t(p.place)}</a>
                  </td>
                  <td className="text-end text-nowrap">
                    {count(p.id, "loaded", "changed")} / {Object.keys(status[p.id]).length}
                  </td>
                  <td>{buttons([p.id], true)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="card-body small text-secondary mb-0">
          {t("Institutions that are missing are added too, and names are corrected to the official ones. Removing gives the old names back.")}
        </p>
      </section>

      <section className="card mb-4" id="sources">
        <div className="card-body pb-0">
          <h2 className="h5">{t("Where the data comes from")}</h2>
        </div>
        <div className="table-responsive" tabIndex={0} role="region" aria-label={t("Where the data comes from")}>
          <table className="table mb-0">
            <thead>
              <tr>
                <th>{t("Document")}</th>
                <th>{t("Used for")}</th>
                <th>{t("Published")}</th>
                <th>{t("Kind of figures")}</th>
              </tr>
            </thead>
            <tbody>
              {data.sources.map((s) => (
                <tr key={s.id}>
                  <td style={{ minWidth: "16rem" }}>
                    <a href={s.url} target="_blank" rel="noreferrer">
                      {s.title}
                      <i className="bi bi-box-arrow-up-right ms-1 small" aria-hidden />
                    </a>
                    <div className="small text-secondary">{s.publisher}</div>
                    {s.sha256 && (
                      <details className="small text-secondary">
                        <summary>{t("Checksum of the file (SHA-256)")}</summary>
                        <code className="text-break">{s.sha256}</code>
                      </details>
                    )}
                  </td>
                  <td className="small" style={{ minWidth: "14rem" }}>{t(s.used_for)}</td>
                  <td className="text-nowrap">{sourceDate(s.published)}</td>
                  <td>{t(SOURCE_STATUS[s.status])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card mb-4" id="goals">
        <div className="card-body">
          <h2 className="h5">{t("Strategic goals")}</h2>
          <p className="small text-secondary">
            {t("In the words of the plan. Open a goal to see its chapters and targets.")}
          </p>
          {data.goals.map((g) => (
            <details key={g.code} className="border-top py-3">
              <summary>
                <span className="fw-medium">{g.title}</span>{" "}
                <StateBadge state={status.goals[`goal:${g.code}`]} />
              </summary>
              <p className="mt-2 mb-1" lang="en">{g.description}</p>
              <div className="small text-secondary">{institution(g.institution)}</div>
              <div className="small mb-3">
                <SourceLink source={source(g.source)} page={g.page} />
              </div>
              {g.chapters.map((c) => (
                <div key={c.code} className="mb-3 ps-3 border-start">
                  <h3 className="h6 mb-0">{c.title}</h3>
                  <div className="small text-secondary">
                    {institution(c.institution)} · {t("Targets for {year}", { year: c.target_year })}
                    {c.earlier > 0 && ` · ${t("{n} earlier targets not loaded", { n: c.earlier })}`}
                  </div>
                  <ul className="small mb-0" lang="en">
                    {c.targets.map((x) => (
                      <li key={x.text}>
                        {x.text}{" "}
                        <a
                          href={sourceAddress({ url: source(g.source).url, page: x.page })}
                          target="_blank"
                          rel="noreferrer"
                          className="text-nowrap"
                        >
                          {t("page {n}", { n: x.page })}
                        </a>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </details>
          ))}
        </div>
      </section>

      <section className="card mb-4" id="indicators">
        <div className="card-body pb-0">
          <h2 className="h5">{t("Indicators")}</h2>
          <p className="small text-secondary">
            {t("A star marks a preliminary value. The value of 2022 is the starting point.")}
          </p>
        </div>
        <div className="table-responsive" tabIndex={0} role="region" aria-label={t("Indicators")}>
          <table className="table mb-0">
            <thead>
              <tr>
                <th>{t("Indicator")}</th>
                {[2022, ...YEARS].map((y) => (
                  <th key={y} className="text-end">{y}</th>
                ))}
                <th className="text-end text-nowrap">{t("Target 2030")}</th>
                <th>{t("Source")}</th>
              </tr>
            </thead>
            <tbody>
              {data.indicators.map((i) => {
                const others = i.values.filter((v) => v.source !== i.source);
                return (
                  <tr key={i.code}>
                    <td style={{ minWidth: "16rem" }}>
                      {i.name} <span className="text-secondary">({i.unit})</span>
                      <div className="small text-secondary">{institution(i.institution)}</div>
                      {i.note && <div className="small">{t(i.note)}</div>}
                      <Breakdowns indicator={i} source={source} />
                    <StateBadge state={status.indicators[`indicator:${i.code}`]} />
                    </td>
                    <td className="text-end">{num(i.baseline.value)}</td>
                    {YEARS.map((y) => {
                      const v = i.values.find((x) => x.year === y);
                      return (
                        <td key={y} className="text-end text-nowrap">
                          {v ? num(v.value) : "—"}
                          {v?.preliminary && "*"}
                        </td>
                      );
                    })}
                    <td className="text-end">{i.target ? num(i.target.value) : "—"}</td>
                    <td className="small" style={{ minWidth: "13rem" }}>
                      <SourceLink source={source(i.source)} locator={i.locator} url={i.url} />
                      {others.map((v) => (
                        <SourceLink key={v.year} source={source(v.source)} locator={v.locator} prefix={`${v.year}: `} />
                      ))}
                      {i.target && (
                        <SourceLink source={source(i.target.source)} locator={i.target.locator} prefix="2030: " />
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <BudgetTable
        rows={data.budget}
        year={year}
        onYear={setYear}
        name={institution}
        original={(code) => data.institutions.find((i) => i.code === code)?.original_name ?? ""}
        source={source}
        states={status.budget}
      />

      <ProjectTable rows={data.projects} name={institution} source={source} states={status.projects} />

      <section className="card mb-4">
        <div className="card-body">
          <h2 className="h5">{t("What is missing or needs care")}</h2>
          <ul className="mb-0">
            {GAPS.map((g) => (
              <li key={g}>{t(g)}</li>
            ))}
          </ul>
        </div>
      </section>

      {publishing !== null && (
        <Confirm
          title={t(publishing ? "Show the official indicators to the public?" : "Take the official indicators off the public page?")}
          action={t(publishing ? "Publish" : "Take off")}
          busy={busy}
          error={error}
          onConfirm={publish}
          onClose={() => setPublishing(null)}
        >
          <p className="mb-0">
            {t(
              publishing
                ? "Anybody can then read and download them, with their documents. Indicators that a person changed are left out; publish those on their own page."
                : "They stay in the system for signed-in users.",
            )}
          </p>
        </Confirm>
      )}

      {asking && (
        <Confirm
          title={t(asking.action === "load" ? "Load the official data?" : "Remove the official data?")}
          action={t(asking.action === "load" ? "Load" : "Remove")}
          danger={asking.action === "purge"}
          busy={busy}
          error={error}
          onConfirm={run}
          onClose={() => setAsking(null)}
        >
          <p>
            {asking.sections.map((s) => t(PARTS.find((p) => p.id === s)!.title)).join(", ")}
          </p>
          <p className="mb-0">
            {t(
              asking.action === "load"
                ? "Everybody who may see these pages sees the figures at once. Records that are already there are not changed."
                : "Only records that were loaded from this page are deleted, for good. What people entered or changed stays.",
            )}
          </p>
        </Confirm>
      )}
    </div>
  );
}

function StateBadge({ state }: { state: State }) {
  const { t } = useI18n();
  const [label, tone] = STATE[state];
  return <span className={`badge badge-soft-${tone} text-wrap text-start mt-1`}>{t(label)}</span>;
}

// The groups in the order of the page Inclusion & Parity. Names of
// municipalities are the same in all languages.
const GROUPS: Record<string, string> = {
  female: "Female",
  male: "Male",
  with_disability: "With disability",
  without_disability: "Without disability",
  aileu: "Aileu",
  ainaro: "Ainaro",
  atauro: "Ataúro",
  baucau: "Baucau",
  bobonaro: "Bobonaro",
  covalima: "Covalima",
  dili: "Dili",
  ermera: "Ermera",
  lautem: "Lautém",
  liquica: "Liquiçá",
  manatuto: "Manatuto",
  manufahi: "Manufahi",
  raeoa: "RAEOA (Oé-Cusse Ambeno)",
  viqueque: "Viqueque",
};
const DIMENSION: Record<DimensionCode, string> = {
  sex: "By sex",
  disability: "By disability",
  municipality: "By municipality",
};

/** The figures of an indicator by group, each with its document. */
function Breakdowns({ indicator, source }: { indicator: Indicator; source: (id: string) => Source }) {
  const { t } = useI18n();
  const all = indicator.breakdowns ?? [];
  const dimensions = [...new Set(all.map((b) => b.dimension))];
  return dimensions.map((d) => {
    const years = all.filter((b) => b.dimension === d);
    return (
      <details key={d} className="small my-1">
        <summary className="py-1">{t(DIMENSION[d])}</summary>
        <table className="table table-sm mb-1">
          <thead>
            <tr>
              <th>{t("Group")}</th>
              {years.map((b) => (
                <th key={b.year} className="text-end">{b.year}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.keys(years[0].values).map((group) => (
              <tr key={group}>
                <td>{t(GROUPS[group])}</td>
                {years.map((b) => (
                  <td key={b.year} className="text-end">{num(b.values[group])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <SourceLink source={source(years[0].source)} locator={years[0].locator} url={years[0].url} />
      </details>
    );
  });
}

/** The document and the place in it. */
function SourceLink({
  source,
  locator,
  page,
  url,
  prefix = "",
}: {
  source: Source;
  locator?: string;
  page?: number;
  url?: string;
  prefix?: string;
}) {
  const { t } = useI18n();
  return (
    <div>
      {prefix}
      <a href={url || sourceAddress({ url: source.url, page, locator })} target="_blank" rel="noreferrer">
        {source.title}
      </a>
      <span className="text-secondary">, {page ? t("page {n}", { n: page }) : locator}</span>
    </div>
  );
}

function BudgetTable({
  rows,
  year,
  onYear,
  name,
  original,
  source,
  states,
}: {
  rows: Budget[];
  year: number;
  onYear: (year: number) => void;
  name: (code: string) => string;
  original: (code: string) => string;
  source: (id: string) => Source;
  states: Record<string, State>;
}) {
  const { t } = useI18n();
  const { sorted, sort, setSort } = useSorted(rows, {
    name: (b) => name(b.institution),
    initial: (b) => b.initial,
    final: (b) => b.final,
    spent: (b) => b.spent,
    share: (b) => (b.final ? b.spent / b.final : null),
  });
  const shown = sorted.filter((b) => b.year === year);
  const add = (field: "initial" | "final" | "spent") => shown.reduce((n, b) => n + b[field], 0);
  const share = (spent: number, final: number) => (final ? `${Math.round((spent / final) * 100)}%` : "—");
  return (
    <section className="card mb-4" id="budget">
      <div className="card-body pb-0">
        <div className="d-flex flex-wrap justify-content-between align-items-start gap-3">
          <div>
            <h2 className="h5">{t("Budget by institution")}</h2>
            <p className="small text-secondary">
              {t("In US dollars. The documents give thousands. Spending until {date}.", {
                date: sourceDate(shown[0]?.until ?? ""),
              })}
            </p>
          </div>
          <div>
            <label className="form-label small mb-1" htmlFor="official-year">{t("Year")}</label>
            <select
              id="official-year"
              className="form-select form-select-sm"
              data-filter
              value={year}
              onChange={(e) => onYear(Number(e.target.value))}
            >
              {YEARS.map((y) => (
                <option key={y}>{y}</option>
              ))}
            </select>
          </div>
        </div>
      </div>
      <div className="table-responsive" tabIndex={0} role="region" aria-label={t("Budget by institution")}>
        <table className="table mb-0">
          <thead>
            <tr>
              <SortTh by="name" sort={sort} onSort={setSort}>{t("Institution")}</SortTh>
              <SortTh by="initial" sort={sort} onSort={setSort} className="text-end">{t("First budget")}</SortTh>
              <SortTh by="final" sort={sort} onSort={setSort} className="text-end">{t("Budget after changes")}</SortTh>
              <SortTh by="spent" sort={sort} onSort={setSort} className="text-end">{t("Spent")}</SortTh>
              <SortTh by="share" sort={sort} onSort={setSort} className="text-end">{t("Share spent")}</SortTh>
              <th>{t("Source")}</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((b) => (
              <tr key={b.institution}>
                <td style={{ minWidth: "15rem" }}>
                  {name(b.institution)}
                  <div className="small text-secondary" lang="pt">{original(b.institution)}</div>
                    <StateBadge state={states[`ceiling:${b.institution}:${b.year}`]} />
                </td>
                <td className="text-end">{usd(b.initial)}</td>
                <td className="text-end">{usd(b.final)}</td>
                <td className="text-end">{usd(b.spent)}</td>
                <td className="text-end">{share(b.spent, b.final)}</td>
                <td className="small" style={{ minWidth: "12rem" }}>
                  <SourceLink source={source(b.source)} page={b.page} />
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="fw-semibold">
              <td>{t("Total of these institutions")}</td>
              <td className="text-end">{usd(add("initial"))}</td>
              <td className="text-end">{usd(add("final"))}</td>
              <td className="text-end">{usd(add("spent"))}</td>
              <td className="text-end">{share(add("spent"), add("final"))}</td>
              <td />
            </tr>
          </tfoot>
        </table>
      </div>
    </section>
  );
}

function ProjectTable({
  rows,
  name,
  source,
  states,
}: {
  rows: Project[];
  name: (code: string) => string;
  source: (id: string) => Source;
  states: Record<string, State>;
}) {
  const { t } = useI18n();
  const { sorted, sort, setSort } = useSorted(rows, {
    title: (p) => p.title,
    signed: (p) => p.signed,
    value: (p) => p.value,
    paid: (p) => p.paid,
    balance: (p) => p.balance,
  });
  return (
    <section className="card mb-4" id="projects">
      <div className="card-body pb-0">
        <h2 className="h5">{t("Projects")}</h2>
        <p className="small text-secondary">
          {t("A selection of 13 large contracts of the State that run over several years, with payments until 31 December 2024.")}
        </p>
      </div>
      <div className="table-responsive" tabIndex={0} role="region" aria-label={t("Projects")}>
        <table className="table mb-0">
          <thead>
            <tr>
              <SortTh by="title" sort={sort} onSort={setSort}>{t("Project")}</SortTh>
              <th>{t("Contractor")}</th>
              <SortTh by="signed" sort={sort} onSort={setSort}>{t("Signed")}</SortTh>
              <SortTh by="value" sort={sort} onSort={setSort} className="text-end">{t("Contract value")}</SortTh>
              <SortTh by="paid" sort={sort} onSort={setSort} className="text-end">{t("Paid")}</SortTh>
              <SortTh by="balance" sort={sort} onSort={setSort} className="text-end">{t("Still to pay")}</SortTh>
              <th>{t("Source")}</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((p) => (
              <tr key={p.code}>
                  <td style={{ minWidth: "17rem" }}>
                    {p.title}
                    <div className="small text-secondary">{name(p.institution)}</div>
                    <div className="small text-secondary">{t("Name in the source")}: {p.original_title}</div>
                    <StateBadge state={states[`project:${p.code}`]} />
                  </td>
                  <td className="small" style={{ minWidth: "11rem" }}>{p.contractor}</td>
                  <td className="text-nowrap">{sourceDate(p.signed)}</td>
                  <td className="text-end">{usd(p.value)}</td>
                  <td className="text-end">{usd(p.paid)}</td>
                  <td className="text-end">{usd(p.balance)}</td>
                  <td className="small" style={{ minWidth: "12rem" }}>
                    <SourceLink source={source(p.source)} page={p.page} />
                  </td>
                                </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
