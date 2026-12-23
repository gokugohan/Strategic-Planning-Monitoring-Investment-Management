"use client";

import { useEffect, useState } from "react";

import { ResourceManager, type ColumnDef, type FieldDef } from "@/components/ResourceManager";
import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";

const TABS = ["ministries", "sectors", "municipalities", "funding-sources", "appraisal-criteria"] as const;
type Tab = (typeof TABS)[number];

export default function ReferenceDataPage() {
  const { t } = useI18n();
  const [active, setActive] = useState<Tab>("ministries");
  const [version, setVersion] = useState(0);
  const [error, setError] = useState("");
  const [sectors, setSectors] = useState<{ value: number; label: string }[]>([]);

  useEffect(() => {
    apiFetch<Paginated<{ id: number; name: string }>>("/api/portal/sectors/?page_size=200")
      .then((d) => setSectors(d.results.map((s) => ({ value: s.id, label: s.name }))))
      .catch(() => {}); // the sector stays empty in the form; the list itself reports the failure
  }, [active]);

  /** Only for an empty list; the server refuses otherwise. */
  async function propose() {
    setError("");
    try {
      await apiFetch("/api/portal/appraisal-criteria/propose/", { method: "POST" });
      setVersion(version + 1);
    } catch (e) {
      setError(errorText(e, t("c.saveFailed")));
    }
  }

  const sourceTypes = { government: t("Government"), donor: t("Development partner") };
  const code = (example: string): FieldDef => ({
    name: "code", label: t("c.code"), type: "text", required: true, placeholder: example,
  });
  const name: FieldDef = { name: "name", label: t("c.name"), type: "text", required: true };
  const columns: ColumnDef[] = [
    { key: "code", label: t("c.code") },
    { key: "name", label: t("c.name") },
  ];

  const lists: Record<Tab, { title: string; subtitle: string; columns: ColumnDef[]; fields: FieldDef[] }> = {
    ministries: {
      title: t("c.ministries"),
      subtitle: t("Ministries that plan, propose projects and report results."),
      columns: [
        ...columns,
        { key: "sector_name", label: t("c.sector") },
        { key: "is_active", label: t("c.status"), bool: true },
      ],
      fields: [
        code("MOF"),
        name,
        { name: "sector", label: t("c.sector"), type: "select", options: sectors, numericValue: true },
        { name: "is_active", label: t("c.active"), type: "checkbox" },
      ],
    },
    sectors: {
      title: t("Sectors"),
      subtitle: t("Sectors that group ministries and programmes."),
      columns,
      fields: [code("ECON"), name],
    },
    municipalities: {
      title: t("Municipalities"),
      subtitle: t("Municipalities where projects and data belong."),
      columns,
      fields: [code("DIL"), name],
    },
    "funding-sources": {
      title: t("Funding sources"),
      subtitle: t("State budget and development partners."),
      columns: [...columns, { key: "source_type", label: t("Type"), words: sourceTypes }],
      fields: [
        code("GOV-01"),
        name,
        {
          name: "source_type",
          label: t("Type"),
          type: "select",
          required: true,
          options: Object.entries(sourceTypes).map(([value, label]) => ({ value, label })),
        },
      ],
    },
    "appraisal-criteria": {
      title: t("Appraisal criteria"),
      subtitle: t("What reviewers score in a project proposal, from 0 to 5. A weight counts in proportion to the others; scores already given keep theirs."),
      columns: [
        { key: "order", label: t("Order") },
        { key: "name", label: t("c.name") },
        { key: "weight", label: t("Weight"), amount: true },
        { key: "is_active", label: t("c.status"), bool: true },
      ],
      fields: [
        name,
        { name: "description", label: t("What to look at"), type: "text" },
        { name: "weight", label: `${t("Weight")} (1–100)`, type: "number", numericValue: true, required: true },
        { name: "order", label: t("Order"), type: "number", numericValue: true, required: true },
        { name: "is_active", label: t("c.active"), type: "checkbox" },
      ],
    },
  };

  return (
    <div>
      <h1 className="h3 mb-1">{t("Reference data")}</h1>
      <p className="text-secondary">{t("Lists used in forms and filters across the system.")}</p>
      <ul className="nav nav-pills gap-1 mb-3">
        {TABS.map((tab) => (
          <li key={tab} className="nav-item">
            <button
              type="button"
              className={`nav-link ${active === tab ? "active" : ""}`}
              aria-current={active === tab ? "page" : undefined}
              onClick={() => setActive(tab)}
            >
              {lists[tab].title}
            </button>
          </li>
        ))}
      </ul>
      {active === "appraisal-criteria" && (
        <div className="mb-3">
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={propose}>
            {t("Start with the nine criteria of the specification")}
          </button>
          {error && <div className="alert alert-danger py-2 mt-2 mb-0" role="alert">{error}</div>}
        </div>
      )}
      <ResourceManager key={`${active}-${version}`} endpoint={`/api/portal/${active}/`} {...lists[active]} />
    </div>
  );
}
