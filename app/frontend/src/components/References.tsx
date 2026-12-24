"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { SOURCE_STATUS, sourceAddress, sourceDate, type Reference } from "@/lib/references";

// Which official figures a page can show. The first match counts; a number at the
// end of the address is one record, whose exact page is then given.
const PAGES: [address: RegExp, sections: string][] = [
  [/^\/planning\/(?:strategy|results-chain|goals)(?:\/(\d+))?$/, "goals"],
  [/^\/planning\/indicators(?:\/(\d+))?$/, "indicators"],
  [/^\/monitoring\/progress$/, "indicators"],
  [/^\/budget$/, "budget"],
  [/^\/(?:implementation\/projects|appraisal\/proposals)(?:\/(\d+))?$/, "projects"],
  [/^\/evaluation\/map$/, "projects"],
  [/^\/overview\/inclusion$/, "breakdowns"],
  [/^\/(?:overview|evaluation\/reports)(?:\/|$)/, "goals,indicators,budget,projects"],
];

/** The documents that the official figures on this page were taken from.
 * Shows nothing on pages without such figures. */
export function References({ path }: { path: string }) {
  const [found, setFound] = useState<{ path: string; list: Reference[] | null } | null>(null);

  useEffect(() => {
    const page = PAGES.find(([address]) => address.test(path));
    if (!page) return;
    let current = true;
    const id = path.match(page[0])?.[1];
    apiFetch<Reference[]>(`/api/references/?sections=${page[1]}${id ? `&id=${id}` : ""}`).then(
      (list) => current && setFound({ path, list }),
      () => current && setFound({ path, list: null }),
    );
    return () => {
      current = false;
    };
  }, [path]);

  if (found?.path !== path) return null;
  return <ReferenceCard list={found.list} />;
}

/** The list itself; null when it could not be loaded. */
export function ReferenceCard({ list }: { list: Reference[] | null }) {
  const { t } = useI18n();
  if (list?.length === 0) return null;
  return (
    <section className="card mt-4" aria-labelledby="references">
      <div className="card-body">
        <h2 id="references" className="h6">{t("References")}</h2>
        {list === null ? (
          <p className="small mb-0">{t("The references could not be loaded.")}</p>
        ) : (
          <>
            <p className="small text-secondary">
              {t("The official figures on this page were taken from these documents. Other figures were entered by the users of the system.")}
            </p>
            <ol className="small mb-0">
              {list.map((r) => (
                <li key={[r.id, r.locator, r.page, r.year].join()}>
                  {r.publisher}, <a href={sourceAddress(r)} target="_blank" rel="noreferrer">{r.title}</a>
                  {r.page ? `, ${t("page {n}", { n: r.page })}` : r.locator ? `, ${r.locator}` : ""}
                  {r.year ? ` (${r.year})` : ""}. {t(SOURCE_STATUS[r.status])}, {sourceDate(r.published)}.
                </li>
              ))}
            </ol>
          </>
        )}
      </div>
    </section>
  );
}
