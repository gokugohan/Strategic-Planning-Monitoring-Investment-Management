"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

interface Catalogue {
  indicator_count: number;
  datasets: { key: string; name: string; description: string; downloads: Record<string, string> }[];
}

const sentence = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** What is published as open data, with the public download links. */
export function OpenDataPanel({ canPublish }: { canPublish: boolean }) {
  const { t } = useI18n();
  const [data, setData] = useState<Catalogue | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    apiFetch<Catalogue>("/api/open-data/").then(setData).catch(() => setFailed(true));
  }, []);

  return (
    <div className="card">
      <div className="card-body">
        <h2 className="h6 mb-1">
          <i className="bi bi-globe2 me-1" aria-hidden="true" />
          {t("Open data")}
        </h2>
        <p className="small text-secondary">
          {t("Anyone can download these files without logging in. They hold the published indicators and their values for locked reporting periods only; values of open periods are held back until they are checked.")}
        </p>
        {failed ? (
          <div className="small text-danger">{t("Could not load the open data catalogue.")}</div>
        ) : !data ? (
          <div className="small text-secondary">{t("Loading…")}</div>
        ) : (
          <>
            <p className="small mb-2">
              {t("Published indicators: {n}", { n: data.indicator_count })}
              {data.indicator_count === 0 && canPublish && <> {t("Publish one with the Open data switch on its page.")}</>}
            </p>
            <ul className="list-unstyled small mb-2">
              {data.datasets.map((d) => (
                <li key={d.key} className="d-flex flex-wrap align-items-center gap-2 py-1 border-top">
                  <span className="me-auto">{t(sentence(d.name.replace("Open data: ", "")))}</span>
                  {Object.entries(d.downloads).map(([fmt, url]) => (
                    <a key={fmt} className="btn btn-sm btn-outline-secondary" href={url} target="_blank" rel="noopener noreferrer">
                      {fmt.toUpperCase()}
                    </a>
                  ))}
                </li>
              ))}
            </ul>
            <p className="small text-secondary mb-0">
              {t("Public address of the catalogue:")} <code>{data.datasets[0]?.downloads.json.replace(/indicators\/\?fmt=json$/, "")}</code>
            </p>
          </>
        )}
      </div>
    </div>
  );
}
