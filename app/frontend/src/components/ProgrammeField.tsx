"use client";

import { useEffect, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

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
  const { t } = useI18n();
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
        {t("Government programme")}
      </label>
      <select
        id={id}
        className="form-select"
        value={value}
        onChange={(e) => onChange(e.target.value ? Number(e.target.value) : "")}
      >
        <option value="">{t("Not linked")}</option>
        {programmes.map((p) => (
          <option key={p.id} value={p.id}>
            {p.title}
          </option>
        ))}
      </select>
      {failed && <div className="form-text">{t("The programmes could not be loaded. You can link this later.")}</div>}
    </>
  );
}
