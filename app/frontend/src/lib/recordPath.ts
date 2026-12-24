"use client";

import { useParams } from "next/navigation";
import { useEffect } from "react";

/** The part of an address that says what a record is called: "roads-and-bridges". */
function words(name: string): string {
  const all = name
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/['’]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  return all.length <= 60 ? all : all.slice(0, 61).replace(/-[^-]*$/, "").slice(0, 60);
}

/** "/planning/goals/42-roads-and-bridges". Only the number finds the record, so
 * an address without the name, or with an older one, keeps working. */
export function recordPath(base: string, id: number | string, name?: string | null): string {
  const text = words(name ?? "");
  return `${base}/${id}${text && `-${text}`}`;
}

/** The number in the address of the open record. */
export function useRecordId(): string {
  const { id } = useParams<{ id: string }>();
  return id.match(/^(\d+)(?:-|$)/)?.[1] ?? id;
}

/** Writes the present name of the open record into the address. */
export function useRecordAddress(base: string, record: { id: number; title: string } | null | undefined) {
  const path = record ? recordPath(base, record.id, record.title) : null;
  useEffect(() => {
    if (!path || window.location.pathname === path) return;
    window.history.replaceState(null, "", path + window.location.search + window.location.hash);
  }, [path]);
}
