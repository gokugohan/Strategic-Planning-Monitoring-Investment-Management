"use client";

/*
 * Public start page (TOR Deliverable 4): the indicators national planning staff
 * have published, for anyone without logging in. Key figures first, then every
 * indicator under its topic.
 */

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import styles from "@/components/public/public.module.css";
import { Sparkline } from "@/components/public/Sparkline";
import { StatusChip } from "@/components/public/StatusChip";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { fmt, STATUS_ORDER, usePublicText, type PublicDashboard, type PublicIndicator, type Status } from "@/lib/publicText";
import { byTopic, keyFigures } from "@/lib/publicTopics";

const address = (i: PublicIndicator) => `/public/indicators/${encodeURIComponent(i.code)}`;

export default function PublicStartPage() {
  const t = usePublicText();
  const { locale, t: phrase } = useI18n();
  const [data, setData] = useState<PublicDashboard | null>(null);
  const [failed, setFailed] = useState(false);
  const [topic, setTopic] = useState("");
  const [status, setStatus] = useState<Status | "">("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    apiFetch<PublicDashboard>("/api/open-data/dashboard/").then(setData).catch(() => setFailed(true));
  }, []);

  const key = useMemo(() => keyFigures(data?.indicators ?? []), [data]);
  const topics = useMemo(() => byTopic(data?.indicators ?? []), [data]);
  const shown = useMemo(() => {
    const q = search.trim().toLowerCase();
    const fits = (i: PublicIndicator) =>
      (!status || i.status === status) && (!q || `${i.name} ${phrase(i.name)} ${i.code}`.toLowerCase().includes(q));
    return topics
      .filter(([name]) => !topic || name === topic)
      .map(([name, list]) => [name, list.filter(fits)] as const)
      .filter(([, list]) => list.length > 0);
  }, [topics, topic, status, search, phrase]);

  const unit = (i: PublicIndicator) => (i.unit === "%" ? "%" : ` ${phrase(i.unit)}`);
  const counts = data?.summary.by_status ?? {};
  const judged = STATUS_ORDER.filter((s) => s !== "no_target" && s !== "no_data" && counts[s]);

  return (
    <>
      <div className={styles.hero}>
        <div className="container-xl">
          <h1 className="fw-bold mb-2">{t("title")}</h1>
          <p className="mb-0">{t("subtitle")}</p>
        </div>
      </div>
      <div className="container-xl pb-4">
        {!data ? (
          <div className={styles.panel} style={{ marginTop: "-3.5rem" }} role={failed ? "alert" : "status"}>
            {failed ? t("loadError") : phrase("common.loading")}
          </div>
        ) : data.summary.indicators === 0 ? (
          <div className={styles.panel} style={{ marginTop: "-3.5rem" }}>{t("nonePublished")}</div>
        ) : (
          <>
            <h2 className="visually-hidden">{t("keyFigures")}</h2>
            <ul className={styles.keyFigures}>
              {key.map((i) => (
                <li key={i.code}>
                  <Link href={address(i)} className="stretched-link">{phrase(i.name)}</Link>
                  <span>
                    <span className={styles.big}>{fmt(i.latest, locale)}{i.unit === "%" && "%"}</span>
                    <span className="small text-secondary d-block">{[i.unit !== "%" && phrase(i.unit), i.latest_period].filter(Boolean).join(" · ")}</span>
                  </span>
                </li>
              ))}
            </ul>

            <h2 className="h4 mb-1">{t("allIndicators")}</h2>
            <p className="d-flex flex-wrap align-items-center column-gap-3 row-gap-1 text-secondary mb-3">
              <span>
                {t("withTarget")
                  .replace("{n}", String(data.indicators.filter((i) => i.target !== null).length))
                  .replace("{total}", String(data.summary.indicators))}
              </span>
              {judged.map((s) => (
                <span key={s} className="text-body text-nowrap">{counts[s]} <StatusChip status={s} /></span>
              ))}
              <Link href="/public/about#status">{t("readAbout")}</Link>
            </p>

            <div className="row g-2 mb-4 align-items-end">
              <div className="col-12 col-md-5">
                <label className="form-label small mb-1" htmlFor="p-search">{t("search")}</label>
                <input id="p-search" type="search" className="form-control" value={search} onChange={(e) => setSearch(e.target.value)} />
              </div>
              <div className="col-6 col-md-4">
                <label className="form-label small mb-1" htmlFor="p-topic">{t("topic")}</label>
                <select id="p-topic" className="form-select" value={topic} onChange={(e) => setTopic(e.target.value)}>
                  <option value="">{t("allTopics")}</option>
                  {topics.map(([name, list]) => <option key={name} value={name}>{phrase(name)} ({list.length})</option>)}
                </select>
              </div>
              <div className="col-6 col-md-3">
                <label className="form-label small mb-1" htmlFor="p-status">{t("status")}</label>
                <select id="p-status" className="form-select" value={status} onChange={(e) => setStatus(e.target.value as Status | "")}>
                  <option value="">{t("allStatuses")}</option>
                  {STATUS_ORDER.filter((s) => counts[s]).map((s) => <option key={s} value={s}>{t(`status.${s}`)} ({counts[s]})</option>)}
                </select>
              </div>
            </div>

            <div aria-live="polite">
              {shown.length === 0 && (
                <p>
                  {t("noneMatch")}{" "}
                  <button type="button" className="btn btn-link p-0 align-baseline" onClick={() => { setSearch(""); setTopic(""); setStatus(""); }}>{t("clear")}</button>
                </p>
              )}
            </div>
            {shown.map(([name, list]) => (
              <section key={name} className={styles.topic}>
                <h2 className="h5">{phrase(name)}</h2>
                <ul className={styles.rows}>
                  {list.map((i) => (
                    <li key={i.code} className={styles.row}>
                      <div>
                        <Link href={address(i)} className="stretched-link">{phrase(i.name)}</Link>
                        {i.description && <div className="small text-secondary">{phrase(i.description.split("\n")[0])}</div>}
                      </div>
                      <div>
                        <span className={styles.value}>{fmt(i.latest, locale)}</span>
                        {i.latest !== null && <span className="small">{unit(i)}</span>}
                        <div className="small text-secondary">{i.latest_period}</div>
                      </div>
                      <div><Sparkline values={i.series.map((p) => p.value)} /></div>
                      <div className={i.target === null ? "d-none d-lg-block" : undefined}>
                        <StatusChip status={i.status} />
                        {i.target !== null && (
                          <div className="small text-secondary">
                            {t("target")}: {fmt(i.target, locale)}{i.unit === "%" && "%"}
                            {i.target_year ? ` ${t("by")} ${i.target_year}` : ""}
                          </div>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </>
        )}
      </div>
    </>
  );
}
