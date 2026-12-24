"use client";

import { useMemo, useState, type CSSProperties, type ReactNode } from "react";

/** The column a list is sorted by; "" is its usual order. "-name" is descending. */
export type Sort = string;

/** A column heading that sorts: first upwards, then downwards, then as before. */
export function SortTh({
  by,
  sort,
  onSort,
  children,
  className = "",
  style,
}: {
  by: string;
  sort: Sort;
  onSort: (sort: Sort) => void;
  children: ReactNode;
  className?: string;
  style?: CSSProperties;
}) {
  const up = sort === by;
  const down = sort === `-${by}`;
  return (
    <th
      scope="col"
      className={className}
      style={style}
      aria-sort={up ? "ascending" : down ? "descending" : undefined}
    >
      <button type="button" className="sort-button" onClick={() => onSort(up ? `-${by}` : down ? "" : by)}>
        {children}
        <i
          className={`bi ${up ? "bi-sort-up" : down ? "bi-sort-down" : "bi-arrow-down-up sort-idle"}`}
          aria-hidden
        />
      </button>
    </th>
  );
}

type Value = string | number | boolean | null | undefined;

/** Sorts rows that are all in the browser. Empty values stay last. */
export function useSorted<T>(rows: T[], columns: Record<string, (row: T) => Value>) {
  const [sort, setSort] = useState<Sort>("");
  const sorted = useMemo(() => {
    const value = columns[sort.replace(/^-/, "")];
    if (!value) return rows;
    const way = sort.startsWith("-") ? -1 : 1;
    const empty = (v: Value) => v === null || v === undefined || v === "";
    return [...rows].sort((a, b) => {
      const [x, y] = [value(a), value(b)];
      if (empty(x) || empty(y)) return Number(empty(x)) - Number(empty(y));
      if (typeof x === "string" && typeof y === "string")
        return way * x.localeCompare(y, undefined, { numeric: true });
      return way * (Number(x) - Number(y));
    });
    // The columns are the same functions at every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, sort]);
  return { sorted, sort, setSort };
}

/** ``&ordering=`` for a list sorted by the server. */
export const ordering = (sort: Sort) => (sort ? `&ordering=${sort}` : "");
