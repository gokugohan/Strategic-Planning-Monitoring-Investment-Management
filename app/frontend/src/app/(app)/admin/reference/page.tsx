"use client";

import { useEffect, useState } from "react";

import { ResourceManager } from "@/components/ResourceManager";
import { apiFetch, type Paginated } from "@/lib/api";

const TABS = [
  { key: "ministries", label: "Ministries", icon: "bi-bank" },
  { key: "sectors", label: "Sectors", icon: "bi-diagram-3" },
  { key: "municipalities", label: "Municipalities", icon: "bi-geo-alt" },
  { key: "funding-sources", label: "Funding Sources", icon: "bi-wallet2" },
];

export default function ReferenceDataPage() {
  const [activeTab, setActiveTab] = useState("ministries");
  const [sectorOptions, setSectorOptions] = useState<{ value: number; label: string }[]>([]);

  useEffect(() => {
    apiFetch<Paginated<{ id: number; name: string }>>("/api/portal/sectors/?page_size=200")
      .then((d) => setSectorOptions(d.results.map((s) => ({ value: s.id, label: s.name }))))
      .catch(() => {});
  }, []);

  return (
    <div>
      {/* Page Header */}
      <div className="mb-4">
        <h1 className="h3 fw-semibold mb-1">Reference Data</h1>
        <p className="text-secondary mb-0">
          Manage core lookup data used across the system — ministries, sectors, municipalities, and funding sources.
        </p>
      </div>

      {/* Tab Navigation */}
      <div
        className="d-flex gap-1 mb-4 p-1 rounded-3"
        style={{ backgroundColor: "#f1f5f9", width: "fit-content" }}
        role="tablist"
        aria-label="Reference Data Sections"
      >
        {TABS.map((tab) => {
          const isActive = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              role="tab"
              aria-selected={isActive}
              aria-controls={`tabpanel-${tab.key}`}
              id={`tab-${tab.key}`}
              onClick={() => setActiveTab(tab.key)}
              className="btn btn-sm d-flex align-items-center gap-2"
              style={{
                borderRadius: "0.4rem",
                padding: "0.45rem 0.9rem",
                fontSize: "0.85rem",
                fontWeight: isActive ? 600 : 400,
                backgroundColor: isActive ? "#ffffff" : "transparent",
                color: isActive ? "#0f172a" : "#64748b",
                border: "none",
                boxShadow: isActive ? "0 1px 3px rgba(0,0,0,0.1)" : "none",
                transition: "all 0.15s ease",
              }}
            >
              <i className={`bi ${tab.icon}`} style={{ fontSize: "0.85rem" }} />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Tab Panels */}
      <div
        id="tabpanel-ministries"
        role="tabpanel"
        aria-labelledby="tab-ministries"
        hidden={activeTab !== "ministries"}
      >
        <ResourceManager
          title="Ministries"
          subtitle="Government ministries linked to planning and proposals"
          icon="bi-bank"
          endpoint="/api/portal/ministries/"
          columns={[
            { key: "code", label: "Code", badge: true },
            { key: "name", label: "Ministry Name" },
            { key: "sector_name", label: "Sector" },
            { key: "is_active", label: "Status", bool: true },
          ]}
          fields={[
            { name: "code", label: "Code", type: "text", required: true, placeholder: "e.g. MOF" },
            { name: "name", label: "Ministry Name", type: "text", required: true },
            { name: "sector", label: "Sector", type: "select", options: sectorOptions, numericValue: true },
            { name: "is_active", label: "Active", type: "checkbox" },
          ]}
        />
      </div>

      <div
        id="tabpanel-sectors"
        role="tabpanel"
        aria-labelledby="tab-sectors"
        hidden={activeTab !== "sectors"}
      >
        <ResourceManager
          title="Sectors"
          subtitle="Thematic sectors that group related ministries"
          icon="bi-diagram-3"
          endpoint="/api/portal/sectors/"
          columns={[
            { key: "code", label: "Code", badge: true },
            { key: "name", label: "Sector Name" },
          ]}
          fields={[
            { name: "code", label: "Code", type: "text", required: true, placeholder: "e.g. ECON" },
            { name: "name", label: "Sector Name", type: "text", required: true },
          ]}
        />
      </div>

      <div
        id="tabpanel-municipalities"
        role="tabpanel"
        aria-labelledby="tab-municipalities"
        hidden={activeTab !== "municipalities"}
      >
        <ResourceManager
          title="Municipalities"
          subtitle="Administrative municipalities for geographic targeting"
          icon="bi-geo-alt"
          endpoint="/api/portal/municipalities/"
          columns={[
            { key: "code", label: "Code", badge: true },
            { key: "name", label: "Municipality Name" },
          ]}
          fields={[
            { name: "code", label: "Code", type: "text", required: true, placeholder: "e.g. DIL" },
            { name: "name", label: "Municipality Name", type: "text", required: true },
          ]}
        />
      </div>

      <div
        id="tabpanel-funding-sources"
        role="tabpanel"
        aria-labelledby="tab-funding-sources"
        hidden={activeTab !== "funding-sources"}
      >
        <ResourceManager
          title="Funding Sources"
          subtitle="Budget funding sources — government and donor contributions"
          icon="bi-wallet2"
          endpoint="/api/portal/funding-sources/"
          columns={[
            { key: "code", label: "Code", badge: true },
            { key: "name", label: "Source Name" },
            { key: "source_type", label: "Type" },
          ]}
          fields={[
            { name: "code", label: "Code", type: "text", required: true, placeholder: "e.g. GOV-01" },
            { name: "name", label: "Source Name", type: "text", required: true },
            {
              name: "source_type",
              label: "Type",
              type: "select",
              options: [
                { value: "government", label: "Government" },
                { value: "donor", label: "Donor" },
              ],
              required: true,
            },
          ]}
        />
      </div>
    </div>
  );
}
