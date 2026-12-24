"use client";

import { useEffect, useId, useState, type FormEvent } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { Confirm, Modal } from "@/components/Modal";
import { SortTh, useSorted } from "@/components/SortTh";
import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";

export interface FieldDef {
  name: string;
  label: string;
  type: "text" | "number" | "select" | "checkbox";
  options?: { value: string | number; label: string }[];
  numericValue?: boolean;
  required?: boolean;
  placeholder?: string;
}

export interface ColumnDef {
  key: string;
  label: string;
  /** Show true and false as "Active" and "Inactive". */
  bool?: boolean;
  /** Show an amount with thousands separators. */
  amount?: boolean;
  /** Words for coded values. */
  words?: Record<string, string>;
}

interface Props {
  title: string;
  subtitle?: string;
  endpoint: string;
  /** Further filters of the list, e.g. "&fiscal_year=2026". */
  query?: string;
  columns: ColumnDef[];
  fields: FieldDef[];
  readOnly?: boolean;
  /** What a record is called in messages; its name by default. */
  nameOf?: (row: Row) => string;
}

export type Row = Record<string, unknown> & { id: number };
interface Impact {
  has_dependencies: boolean;
  impacts: { entity: string; count: number; samples: string[] }[];
}

/** A list of simple records with search, add, change and delete. */
export function ResourceManager({ title, subtitle, endpoint, query = "", columns, fields, readOnly = false, nameOf = (row) => String(row.name) }: Props) {
  const { t } = useI18n();
  const uid = useId();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [search, setSearch] = useState("");
  const [form, setForm] = useState<Record<string, unknown> | null>(null);
  const [editing, setEditing] = useState<Row | null>(null);
  const [removing, setRemoving] = useState<Row | null>(null);
  const [impact, setImpact] = useState<Impact | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function load() {
    setFailed(false);
    try {
      setRows((await apiFetch<Paginated<Row>>(`${endpoint}?page_size=200${query}`)).results);
    } catch {
      setFailed(true);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [endpoint, query]);

  function open(row: Row | null) {
    const empty = (f: FieldDef) => (f.type === "checkbox" ? !row : "");
    setForm(Object.fromEntries(fields.map((f) => [f.name, row?.[f.name] ?? empty(f)])));
    setEditing(row);
    setError("");
  }

  async function askRemove(row: Row) {
    setRemoving(row);
    setImpact(null);
    setError("");
    setBusy(true);
    try {
      setImpact(await apiFetch<Impact>(`${endpoint}${row.id}/dependencies/`));
    } catch {
      // Not every list can tell what depends on a record; the server still checks.
    } finally {
      setBusy(false);
    }
  }

  async function run(action: () => Promise<unknown>, done: () => void) {
    setBusy(true);
    setError("");
    try {
      await action();
      done();
      await load();
    } catch (e) {
      setError(errorText(e, t("c.saveFailed")));
    } finally {
      setBusy(false);
    }
  }

  function save(e: FormEvent) {
    e.preventDefault();
    const body = Object.fromEntries(
      fields.map((f) => {
        const value = form?.[f.name];
        return [f.name, f.numericValue ? (value === "" ? null : Number(value)) : value];
      }),
    );
    run(
      () =>
        apiFetch(editing ? `${endpoint}${editing.id}/` : endpoint, {
          method: editing ? "PATCH" : "POST",
          body: JSON.stringify(body),
        }),
      () => setForm(null),
    );
  }

  function cell(row: Row, column: ColumnDef) {
    const value = row[column.key];
    if (column.bool) {
      return (
        <span className={`badge ${value ? "badge-soft-success" : "badge-soft-secondary"}`}>
          {t(value ? "c.active" : "c.inactive")}
        </span>
      );
    }
    if (value === null || value === undefined || value === "") return "—";
    if (column.amount) return Number(value).toLocaleString("en-US");
    return column.words?.[String(value)] ?? String(value);
  }

  const wanted = search.trim().toLowerCase();
  const shown = (rows ?? []).filter((row) =>
    columns.some((c) => String(row[c.key] ?? "").toLowerCase().includes(wanted)),
  );
  const { sorted, sort, setSort } = useSorted(
    shown,
    Object.fromEntries(
      columns.map((c) => [
        c.key,
        (row: Row) =>
          c.amount ? Number(row[c.key] ?? 0) : (c.words?.[String(row[c.key])] ?? (row[c.key] as string | number | boolean)),
      ]),
    ),
  );

  return (
    <div className="card">
      <div className="card-body d-flex flex-wrap align-items-end justify-content-between gap-3">
        <div>
          <h2 className="h5 mb-1">{title}</h2>
          {subtitle && <p className="text-secondary small mb-0">{subtitle}</p>}
        </div>
        <div className="d-flex flex-wrap gap-2">
          <input
            type="search"
            className="form-control w-auto"
            aria-label={t("c.search")}
            placeholder={t("c.search")}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          {!readOnly && (
            <button type="button" className="btn btn-primary" onClick={() => open(null)}>
              <i className="bi bi-plus-lg me-1" aria-hidden />
              {t("c.add")}
            </button>
          )}
        </div>
      </div>

      {failed && (
        <LoadFailed className="mx-3" onRetry={load} />
      )}
      {!rows && !failed && <p className="px-3 text-secondary">{t("c.loading")}</p>}
      {rows && shown.length === 0 && (
        <p className="px-3 text-secondary">{t(rows.length ? "c.nothingFound" : "c.noData")}</p>
      )}
      {shown.length > 0 && (
        <div className="table-responsive">
          <table className="table align-middle mb-0">
            <thead>
              <tr>
                {columns.map((c) => (
                  <SortTh key={c.key} by={c.key} sort={sort} onSort={setSort} className={c.amount ? "text-end" : undefined}>
                    {c.label}
                  </SortTh>
                ))}
                {!readOnly && <th className="text-end">{t("c.actions")}</th>}
              </tr>
            </thead>
            <tbody>
              {sorted.map((row) => (
                <tr key={row.id}>
                  {columns.map((c) => <td key={c.key} className={c.amount ? "text-end" : undefined}>{cell(row, c)}</td>)}
                  {!readOnly && <td className="text-end text-nowrap">
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-secondary me-1"
                      aria-label={`${t("c.edit")}: ${nameOf(row)}`}
                      onClick={() => open(row)}
                    >
                      <i className="bi bi-pencil" aria-hidden />
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-danger"
                      aria-label={`${t("c.delete")}: ${nameOf(row)}`}
                      onClick={() => askRemove(row)}
                    >
                      <i className="bi bi-trash3" aria-hidden />
                    </button>
                  </td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {rows && <div className="card-footer small text-secondary">{t("c.records", { n: shown.length })}</div>}

      {form && (
        <Modal title={`${title}: ${t(editing ? "c.edit" : "c.add")}`} onClose={() => setForm(null)}>
          <form onSubmit={save}>
            {fields.map((f) => {
              const id = `${uid}-${f.name}`;
              const value = form[f.name];
              const set = (v: unknown) => setForm({ ...form, [f.name]: v });
              if (f.type === "checkbox") {
                return (
                  <div key={f.name} className="form-check mb-3">
                    <input
                      id={id}
                      type="checkbox"
                      className="form-check-input"
                      checked={Boolean(value)}
                      onChange={(e) => set(e.target.checked)}
                    />
                    <label className="form-check-label" htmlFor={id}>{f.label}</label>
                  </div>
                );
              }
              return (
                <div key={f.name} className="mb-3">
                  <label className="form-label" htmlFor={id}>
                    {f.label}
                    {f.required && <span className="text-danger" aria-hidden> *</span>}
                  </label>
                  {f.type === "select" ? (
                    <select
                      id={id}
                      className="form-select"
                      required={f.required}
                      value={String(value ?? "")}
                      onChange={(e) => set(e.target.value)}
                    >
                      <option value="">{t("c.select")}</option>
                      {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                    </select>
                  ) : (
                    <input
                      id={id}
                      type={f.type}
                      step={f.type === "number" ? "any" : undefined}
                      className="form-control"
                      required={f.required}
                      placeholder={f.placeholder}
                      value={String(value ?? "")}
                      onChange={(e) => set(e.target.value)}
                    />
                  )}
                </div>
              );
            })}
            {error && <div className="alert alert-danger py-2" role="alert">{error}</div>}
            <div className="d-flex justify-content-end gap-2">
              <button type="button" className="btn btn-outline-secondary" onClick={() => setForm(null)}>
                {t("c.cancel")}
              </button>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                {t(busy ? "c.saving" : "c.save")}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {removing && (
        <Confirm
          title={t("Delete “{name}”?", { name: nameOf(removing) })}
          action={t("c.delete")}
          danger
          busy={busy}
          error={error}
          onConfirm={() =>
            run(() => apiFetch(`${endpoint}${removing.id}/`, { method: "DELETE" }), () => setRemoving(null))
          }
          onClose={() => setRemoving(null)}
        >
          <p className="mb-2">{t("It goes to the recycle bin, from where an administrator can restore it.")}</p>
          {impact?.has_dependencies && (
            <div className="alert alert-warning mb-0">
              {t("These records use it:")}
              <ul className="mb-0">
                {impact.impacts.map((i) => (
                  <li key={i.entity}>
                    {i.entity}: {i.count}
                    {!!i.samples.length && <span className="small"> ({i.samples.join(", ")})</span>}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Confirm>
      )}
    </div>
  );
}
