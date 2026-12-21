"use client";

import { useEffect, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";

interface ProgrammeOption {
  id: number;
  title: string;
}

/** "Government programme" field for the indicator and budget line forms. */
export function ProgrammeField({
  id,
  value,
  onChange,
}: {
  id: string;
  value: number | "";
  onChange: (value: number | "") => void;
}) {
  const [programmes, setProgrammes] = useState<ProgrammeOption[]>([]);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    apiFetch<Paginated<ProgrammeOption>>("/api/programs/?page_size=1000")
      .then((d) => setProgrammes([...d.results].sort((a, b) => a.title.localeCompare(b.title))))
      .catch(() => setFailed(true));
  }, []);
  return (
    <>
      <label className="form-label" htmlFor={id}>
        Government programme
      </label>
      <select
        id={id}
        className="form-select"
        value={value}
        onChange={(e) => onChange(e.target.value ? Number(e.target.value) : "")}
      >
        <option value="">Not linked</option>
        {programmes.map((p) => (
          <option key={p.id} value={p.id}>
            {p.title}
          </option>
        ))}
      </select>
      {failed && <div className="form-text">The programmes could not be loaded. You can link this later.</div>}
    </>
  );
}
