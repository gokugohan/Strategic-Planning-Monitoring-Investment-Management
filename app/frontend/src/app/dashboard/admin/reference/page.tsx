"use client";

import { useEffect, useState } from "react";

import { ResourceManager } from "@/components/ResourceManager";
import { apiFetch, type Paginated } from "@/lib/api";

export default function ReferenceDataPage() {
  const [sectorOptions, setSectorOptions] = useState<{ value: number; label: string }[]>([]);

  useEffect(() => {
    apiFetch<Paginated<{ id: number; name: string }>>("/api/portal/sectors/?page_size=200")
      .then((d) => setSectorOptions(d.results.map((s) => ({ value: s.id, label: s.name }))))
      .catch(() => {});
  }, []);

  return (
    <div>
      <h1 className="h4 fw-semibold mb-3">
        <i className="bi bi-table me-2" />
        Reference Data
      </h1>

      <ResourceManager
        title="Ministries"
        endpoint="/api/portal/ministries/"
        columns={[
          { key: "code", label: "Code" },
          { key: "name", label: "Name" },
          { key: "sector_name", label: "Sector" },
          { key: "is_active", label: "Active" },
        ]}
        fields={[
          { name: "code", label: "Code", type: "text", required: true },
          { name: "name", label: "Name", type: "text", required: true },
          { name: "sector", label: "Sector", type: "select", options: sectorOptions, numericValue: true },
          { name: "is_active", label: "Active", type: "checkbox" },
        ]}
      />

      <ResourceManager
        title="Sectors"
        endpoint="/api/portal/sectors/"
        columns={[
          { key: "code", label: "Code" },
          { key: "name", label: "Name" },
        ]}
        fields={[
          { name: "code", label: "Code", type: "text", required: true },
          { name: "name", label: "Name", type: "text", required: true },
        ]}
      />

      <ResourceManager
        title="Municipalities"
        endpoint="/api/portal/municipalities/"
        columns={[
          { key: "code", label: "Code" },
          { key: "name", label: "Name" },
        ]}
        fields={[
          { name: "code", label: "Code", type: "text", required: true },
          { name: "name", label: "Name", type: "text", required: true },
        ]}
      />

      <ResourceManager
        title="Funding Sources"
        endpoint="/api/portal/funding-sources/"
        columns={[
          { key: "code", label: "Code" },
          { key: "name", label: "Name" },
          { key: "source_type", label: "Type" },
        ]}
        fields={[
          { name: "code", label: "Code", type: "text", required: true },
          { name: "name", label: "Name", type: "text", required: true },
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
  );
}
