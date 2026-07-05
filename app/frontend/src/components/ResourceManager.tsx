"use client";

import { useEffect, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";

export interface FieldDef {
  name: string;
  label: string;
  type: "text" | "select" | "checkbox";
  options?: { value: string | number; label: string }[];
  numericValue?: boolean;
  required?: boolean;
}

export interface ColumnDef {
  key: string;
  label: string;
}

interface Props {
  title: string;
  endpoint: string; // e.g. /api/portal/ministries/
  columns: ColumnDef[];
  fields: FieldDef[];
}

type Row = Record<string, unknown> & { id: number };

function blankForm(fields: FieldDef[]): Record<string, unknown> {
  const f: Record<string, unknown> = {};
  for (const field of fields) f[field.name] = field.type === "checkbox" ? false : "";
  return f;
}

export function ResourceManager({ title, endpoint, columns, fields }: Props) {
  const [rows, setRows] = useState<Row[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState<number | "new" | null>(null);
  const [form, setForm] = useState<Record<string, unknown>>(blankForm(fields));
  const [saving, setSaving] = useState(false);

  async function load() {
    const data = await apiFetch<Paginated<Row>>(`${endpoint}?page_size=200`);
    setRows(data.results);
  }

  useEffect(() => {
    load()
      .catch(() => setError("Failed to load."))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [endpoint]);

  function openNew() {
    setForm(blankForm(fields));
    setEditingId("new");
    setError("");
  }

  function openEdit(row: Row) {
    const f: Record<string, unknown> = {};
    for (const field of fields) {
      const v = row[field.name];
      f[field.name] = v === null || v === undefined ? (field.type === "checkbox" ? false : "") : v;
    }
    setForm(f);
    setEditingId(row.id);
    setError("");
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    const body: Record<string, unknown> = {};
    for (const field of fields) {
      let v = form[field.name];
      if (field.type === "select" && field.numericValue) v = v === "" ? null : Number(v);
      body[field.name] = v;
    }
    try {
      if (editingId === "new") {
        await apiFetch(endpoint, { method: "POST", body: JSON.stringify(body) });
      } else {
        await apiFetch(`${endpoint}${editingId}/`, {
          method: "PATCH",
          body: JSON.stringify(body),
        });
      }
      setEditingId(null);
      await load();
    } catch {
      setError("Save failed (code must be unique).");
    } finally {
      setSaving(false);
    }
  }

  async function remove(id: number) {
    if (!window.confirm("Delete this item?")) return;
    setError("");
    try {
      await apiFetch(`${endpoint}${id}/`, { method: "DELETE" });
      await load();
    } catch {
      setError("Delete failed (item may be in use).");
    }
  }

  function renderCell(row: Row, key: string) {
    const v = row[key];
    if (typeof v === "boolean") return v ? "yes" : "no";
    return v === null || v === undefined || v === "" ? "—" : String(v);
  }

  return (
    <div className="card mb-4">
      <div className="card-header bg-light d-flex align-items-center justify-content-between">
        <span className="fw-semibold">{title}</span>
        <button className="btn btn-sm btn-primary" onClick={openNew}>
          <i className="bi bi-plus-lg me-1" />
          New
        </button>
      </div>

      {error && <div className="alert alert-danger py-2 small m-3 mb-0">{error}</div>}

      {editingId !== null && (
        <form onSubmit={save} className="card-body border-bottom bg-light">
          <div className="row g-3">
            {fields.map((field) => (
              <div key={field.name} className="col-12 col-md-4">
                <label className="form-label small">{field.label}</label>
                {field.type === "text" && (
                  <input
                    className="form-control form-control-sm"
                    required={field.required}
                    value={String(form[field.name] ?? "")}
                    onChange={(e) => setForm({ ...form, [field.name]: e.target.value })}
                  />
                )}
                {field.type === "select" && (
                  <select
                    className="form-select form-select-sm"
                    required={field.required}
                    value={String(form[field.name] ?? "")}
                    onChange={(e) => setForm({ ...form, [field.name]: e.target.value })}
                  >
                    <option value="">—</option>
                    {field.options?.map((o) => (
                      <option key={String(o.value)} value={String(o.value)}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                )}
                {field.type === "checkbox" && (
                  <div className="form-check mt-2">
                    <input
                      className="form-check-input"
                      type="checkbox"
                      checked={Boolean(form[field.name])}
                      onChange={(e) => setForm({ ...form, [field.name]: e.target.checked })}
                    />
                  </div>
                )}
              </div>
            ))}
            <div className="col-12 d-flex gap-2">
              <button type="submit" disabled={saving} className="btn btn-sm btn-primary">
                {saving ? "…" : "Save"}
              </button>
              <button
                type="button"
                className="btn btn-sm btn-outline-secondary"
                onClick={() => setEditingId(null)}
              >
                Cancel
              </button>
            </div>
          </div>
        </form>
      )}

      <div className="table-responsive">
        {loading ? (
          <div className="p-3 text-secondary small">Loading…</div>
        ) : (
          <table className="table table-hover align-middle mb-0">
            <thead className="table-light">
              <tr>
                {columns.map((c) => (
                  <th key={c.key}>{c.label}</th>
                ))}
                <th></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  {columns.map((c) => (
                    <td key={c.key} className="text-secondary">
                      {renderCell(row, c.key)}
                    </td>
                  ))}
                  <td className="text-nowrap">
                    <button
                      className="btn btn-sm btn-outline-primary me-1"
                      onClick={() => openEdit(row)}
                    >
                      <i className="bi bi-pencil" />
                    </button>
                    <button
                      className="btn btn-sm btn-outline-danger"
                      onClick={() => remove(row.id)}
                    >
                      <i className="bi bi-trash" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
