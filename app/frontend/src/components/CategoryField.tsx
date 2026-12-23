"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

interface Dimension {
  code: string;
  label: string;
  categories: { code: string; label: string }[] | null;
}

const CACHE_KEY = "spimis_dimensions";

function cached(): Dimension[] {
  try {
    return JSON.parse(localStorage.getItem(CACHE_KEY) ?? "[]");
  } catch {
    return [];
  }
}

/** Dimensions with their category lists; the last copy is used when offline. */
export function useDimensions(): Dimension[] {
  const [dimensions, setDimensions] = useState<Dimension[]>([]);
  useEffect(() => {
    apiFetch<Dimension[]>("/api/disaggregation-dimensions/")
      .then((d) => {
        setDimensions(d);
        localStorage.setItem(CACHE_KEY, JSON.stringify(d));
      })
      .catch(() => setDimensions(cached()));
  }, []);
  return dimensions;
}

/** Category of a disaggregated value: a list where one exists, else free text. */
export function CategoryField({
  id,
  dimensions,
  dimension,
  value,
  onChange,
  small = false,
  disabled = false,
}: {
  id: string;
  dimensions: Dimension[];
  dimension: string;
  value: string;
  onChange: (value: string) => void;
  small?: boolean;
  disabled?: boolean;
}) {
  const { t } = useI18n();
  const categories = dimensions.find((d) => d.code === dimension)?.categories;
  if (!categories)
    return (
      <input
        id={id}
        required
        disabled={disabled}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={`form-control ${small ? "form-control-sm" : ""}`}
        placeholder={dimension === "age" ? "e.g. 0-14" : ""}
      />
    );
  return (
    <select
      id={id}
      required
      disabled={disabled}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className={`form-select ${small ? "form-select-sm" : ""}`}
    >
      <option value="">{t("Choose…")}</option>
      {categories.map((c) => (
        <option key={c.code} value={c.code}>
          {t(c.label)}
        </option>
      ))}
    </select>
  );
}
