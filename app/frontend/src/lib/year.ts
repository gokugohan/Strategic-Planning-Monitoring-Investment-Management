"use client";

import { useSearchParams } from "next/navigation";
import { useCallback, useEffect } from "react";

const KEPT = "spimis_year";

function valid(raw: string | null): number | null {
  const year = raw && /^\d{4}$/.test(raw) ? Number(raw) : 0;
  return year >= 2000 && year <= 2100 ? year : null;
}

function setAddress(year: number | null) {
  const url = new URL(window.location.href);
  if (year) url.searchParams.set("year", String(year));
  else url.searchParams.delete("year");
  window.history.replaceState(null, "", url);
}

/**
 * The year a page is read for; null means the latest data. It is in the address
 * (?year=2025), so a link or a refresh keeps it, and remembered in this tab for
 * the next page.
 */
export function useYear(): [number | null, (year: number | null) => void] {
  const given = useSearchParams().get("year");
  const kept = typeof window === "undefined" ? null : sessionStorage.getItem(KEPT);
  const year = valid(given ?? kept);

  useEffect(() => {
    if (year) sessionStorage.setItem(KEPT, String(year));
    if (given !== (year ? String(year) : null)) setAddress(year);
  }, [given, year]);

  const choose = useCallback((next: number | null) => {
    if (next) sessionStorage.setItem(KEPT, String(next));
    else sessionStorage.removeItem(KEPT);
    setAddress(next);
  }, []);
  return [year, choose];
}

/** ``path`` with the chosen year, if any. */
export function withYear(path: string, year: number | null, name = "year"): string {
  return year ? `${path}${path.includes("?") ? "&" : "?"}${name}=${year}` : path;
}
