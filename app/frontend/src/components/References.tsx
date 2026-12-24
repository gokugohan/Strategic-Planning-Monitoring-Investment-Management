"use client";

import { useI18n } from "@/lib/i18n";
import { SOURCE_STATUS, sourceAddress, sourceDate, type Reference } from "@/lib/references";

/** The documents behind the official figures of a public page. Inside the system
 * they are on the page Official data. */
export function ReferenceCard({ list }: { list: Reference[] }) {
  const { t } = useI18n();
  if (list.length === 0) return null;
  return (
    <section className="card mt-4" aria-labelledby="references">
      <div className="card-body">
        <h2 id="references" className="h6">{t("References")}</h2>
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
      </div>
    </section>
  );
}
