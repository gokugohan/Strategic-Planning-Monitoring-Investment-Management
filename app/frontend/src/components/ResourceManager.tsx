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
  placeholder?: string;
}

export interface ColumnDef {
  key: string;
  label: string;
  badge?: boolean; // render value as a badge
  bool?: boolean;  // render as a yes/no badge
}

interface Props {
  title: string;
  subtitle?: string;
  icon?: string;
  endpoint: string;
  columns: ColumnDef[];
  fields: FieldDef[];
}

type Row = Record<string, unknown> & { id: number };

function blankForm(fields: FieldDef[]): Record<string, unknown> {
  const f: Record<string, unknown> = {};
  for (const field of fields) f[field.name] = field.type === "checkbox" ? false : "";
  return f;
}

export function ResourceManager({ title, subtitle, icon = "bi-table", endpoint, columns, fields }: Props) {
  const [rows, setRows] = useState<Row[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState<number | "new" | null>(null);
  const [form, setForm] = useState<Record<string, unknown>>(blankForm(fields));
  const [saving, setSaving] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [checkingDependencies, setCheckingDependencies] = useState(false);
  const [dependencyImpacts, setDependencyImpacts] = useState<any>(null);
  const [search, setSearch] = useState("");

  async function load() {
    const data = await apiFetch<Paginated<Row>>(`${endpoint}?page_size=200`);
    setRows(data.results);
  }

  useEffect(() => {
    load()
      .catch(() => setError("Failed to load data. Please refresh."))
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

  function cancel() {
    setEditingId(null);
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
        await apiFetch(`${endpoint}${editingId}/`, { method: "PATCH", body: JSON.stringify(body) });
      }
      setEditingId(null);
      await load();
    } catch {
      setError("Save failed — the code may already be in use or a required field is missing.");
    } finally {
      setSaving(false);
    }
  }

  async function remove(id: number) {
    setDeletingId(id);
    setCheckingDependencies(true);
    setDependencyImpacts(null);
    try {
      // If the backend has dependencies route it returns them, else it might 404
      const res = await apiFetch(`${endpoint}${id}/dependencies/`);
      setDependencyImpacts(res);
    } catch {
      // Ignored: probably endpoint doesn't implement it or 404
    } finally {
      setCheckingDependencies(false);
    }
  }

  async function confirmDelete() {
    if (!deletingId) return;
    try {
      await apiFetch(`${endpoint}${deletingId}/`, { method: "DELETE" });
      await load();
    } catch {
      setError("Delete failed — this item may be referenced by other records.");
    } finally {
      setDeletingId(null);
    }
  }

  function renderCell(row: Row, col: ColumnDef) {
    const v = row[col.key];

    if (col.bool) {
      return v ? (
        <span className="badge rounded-pill" style={{ backgroundColor: "#dcfce7", color: "#166534", fontSize: "0.7rem" }}>
          <i className="bi bi-check me-1" />Active
        </span>
      ) : (
        <span className="badge rounded-pill" style={{ backgroundColor: "#f1f5f9", color: "#64748b", fontSize: "0.7rem" }}>
          Inactive
        </span>
      );
    }

    if (typeof v === "boolean") {
      return v ? (
        <span className="badge rounded-pill" style={{ backgroundColor: "#dcfce7", color: "#166534", fontSize: "0.7rem" }}>
          <i className="bi bi-check me-1" />Yes
        </span>
      ) : (
        <span className="badge rounded-pill" style={{ backgroundColor: "#f1f5f9", color: "#64748b", fontSize: "0.7rem" }}>No</span>
      );
    }

    if (col.badge && v) {
      return (
        <span className="badge rounded-pill fw-medium" style={{ backgroundColor: "#eff6ff", color: "#1d4ed8", fontSize: "0.7rem" }}>
          {String(v)}
        </span>
      );
    }

    return v === null || v === undefined || v === "" ? (
      <span className="text-muted">—</span>
    ) : (
      String(v)
    );
  }

  const filteredRows = rows.filter((row) => {
    if (!search.trim()) return true;
    const q = search.toLowerCase();
    return columns.some((c) => String(row[c.key] ?? "").toLowerCase().includes(q));
  });

  const isEditing = editingId !== null;
  const isNew = editingId === "new";

  return (
    <>
      {/* Delete Confirmation Modal */}
      {deletingId && (
        <>
          <div className="modal-backdrop fade show" style={{ zIndex: 1050 }} />
          <div className="modal fade show d-block" tabIndex={-1} style={{ zIndex: 1055 }}>
            <div className="modal-dialog modal-dialog-centered">
              <div className="modal-content border-0 shadow-lg">
                <div className="modal-body p-4">
                  <div className="text-center mb-4">
                    <div
                      className="d-inline-flex align-items-center justify-content-center rounded-circle mb-3"
                      style={{ width: 56, height: 56, backgroundColor: "#fef2f2" }}
                    >
                      <i className="bi bi-trash3" style={{ fontSize: "1.5rem", color: "#dc2626" }} />
                    </div>
                    <h6 className="fw-bold mb-1">Archive this record?</h6>
                    {!checkingDependencies && !dependencyImpacts?.has_dependencies && (
                      <p className="text-secondary small mb-0">This will move the record to the recycle bin.</p>
                    )}
                  </div>
                  
                  {checkingDependencies ? (
                    <div className="text-center py-4">
                      <div className="spinner-border text-primary spinner-border-sm mb-2" />
                      <p className="text-muted small mb-0">Checking dependencies...</p>
                    </div>
                  ) : dependencyImpacts?.has_dependencies ? (
                    <div className="alert alert-warning mb-4" style={{ fontSize: "0.875rem" }}>
                      <div className="d-flex align-items-center mb-2 fw-semibold" style={{ color: "#b45309" }}>
                        <i className="bi bi-exclamation-triangle-fill me-2" />
                        {dependencyImpacts.warning || "Cascading Impact Warning"}
                      </div>
                      <div className="mt-2">
                        {dependencyImpacts.impacts.map((imp: any, i: number) => (
                          <div key={i} className="mb-2 ms-4 text-dark">
                            <strong>{imp.count} {imp.entity}</strong>
                            {imp.samples && imp.samples.length > 0 && (
                              <div className="text-muted" style={{ fontSize: "0.8rem" }}>
                                E.g. {imp.samples.join(", ")}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null}

                  <div className="d-flex gap-2 mt-4">
                    <button className="btn btn-outline-secondary flex-fill" onClick={() => setDeletingId(null)}>
                      Cancel
                    </button>
                    <button className="btn btn-danger flex-fill" onClick={confirmDelete} disabled={checkingDependencies}>
                      Confirm Archive
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </>
      )}

      <div className="card border-0 shadow-sm mb-4 overflow-hidden">
        {/* Header */}
        <div className="card-header border-bottom d-flex align-items-center justify-content-between py-3 px-4" style={{ backgroundColor: "#fff" }}>
          <div className="d-flex align-items-center gap-3">
            <div
              className="d-flex align-items-center justify-content-center rounded-3"
              style={{ width: 40, height: 40, backgroundColor: "#eff6ff" }}
            >
              <i className={`bi ${icon}`} style={{ color: "#2563eb", fontSize: "1.1rem" }} />
            </div>
            <div>
              <h6 className="fw-bold mb-0" style={{ color: "#0f172a" }}>{title}</h6>
              {subtitle && <p className="text-secondary small mb-0" style={{ fontSize: "0.75rem" }}>{subtitle}</p>}
            </div>
            <span className="badge rounded-pill ms-1" style={{ backgroundColor: "#f1f5f9", color: "#475569", fontSize: "0.7rem" }}>
              {rows.length} records
            </span>
          </div>
          <button
            className="btn btn-sm btn-primary d-flex align-items-center gap-2"
            onClick={openNew}
            style={{ borderRadius: "0.5rem", padding: "0.4rem 0.85rem" }}
          >
            <i className="bi bi-plus-lg" />
            Add New
          </button>
        </div>

        {/* Inline Form */}
        {isEditing && (
          <div className="px-4 py-3 border-bottom" style={{ backgroundColor: "#f8fafc" }}>
            <div className="d-flex align-items-center gap-2 mb-3">
              <i className={`bi ${isNew ? "bi-plus-circle" : "bi-pencil-square"}`} style={{ color: "#2563eb" }} />
              <span className="fw-semibold small" style={{ color: "#1e40af" }}>
                {isNew ? `New ${title.replace(/s$/, "")}` : "Edit Record"}
              </span>
            </div>
            <form onSubmit={save}>
              <div className="row g-3">
                {fields.map((field) => (
                  <div key={field.name} className="col-12 col-md-4">
                    <label className="form-label small fw-medium mb-1" style={{ color: "#374151" }}>
                      {field.label}
                      {field.required && <span className="text-danger ms-1">*</span>}
                    </label>
                    {field.type === "text" && (
                      <input
                        className="form-control form-control-sm"
                        style={{ borderRadius: "0.375rem", borderColor: "#d1d5db" }}
                        required={field.required}
                        placeholder={field.placeholder || `Enter ${field.label.toLowerCase()}`}
                        value={String(form[field.name] ?? "")}
                        onChange={(e) => setForm({ ...form, [field.name]: e.target.value })}
                      />
                    )}
                    {field.type === "select" && (
                      <select
                        className="form-select form-select-sm"
                        style={{ borderRadius: "0.375rem", borderColor: "#d1d5db" }}
                        required={field.required}
                        value={String(form[field.name] ?? "")}
                        onChange={(e) => setForm({ ...form, [field.name]: e.target.value })}
                      >
                        <option value="">— Select —</option>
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
                          id={`chk-${field.name}`}
                          checked={Boolean(form[field.name])}
                          onChange={(e) => setForm({ ...form, [field.name]: e.target.checked })}
                        />
                        <label className="form-check-label small text-secondary" htmlFor={`chk-${field.name}`}>
                          {field.label}
                        </label>
                      </div>
                    )}
                  </div>
                ))}
              </div>

              {error && (
                <div className="alert alert-danger py-2 small mt-3 mb-0 border-0 rounded-3" style={{ backgroundColor: "#fef2f2", color: "#991b1b" }}>
                  <i className="bi bi-exclamation-circle me-2" />
                  {error}
                </div>
              )}

              <div className="d-flex gap-2 mt-3">
                <button
                  type="submit"
                  disabled={saving}
                  className="btn btn-sm btn-primary d-flex align-items-center gap-2"
                  style={{ borderRadius: "0.375rem" }}
                >
                  {saving ? (
                    <span className="spinner-border spinner-border-sm" role="status" />
                  ) : (
                    <i className="bi bi-check-lg" />
                  )}
                  {saving ? "Saving..." : "Save Record"}
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-outline-secondary"
                  style={{ borderRadius: "0.375rem" }}
                  onClick={cancel}
                >
                  Cancel
                </button>
              </div>
            </form>
          </div>
        )}

        {/* Search bar */}
        {rows.length > 5 && !isEditing && (
          <div className="px-4 py-2 border-bottom" style={{ backgroundColor: "#fafafa" }}>
            <div className="position-relative" style={{ maxWidth: "320px" }}>
              <i className="bi bi-search position-absolute" style={{ top: "50%", left: "0.75rem", transform: "translateY(-50%)", color: "#94a3b8", fontSize: "0.85rem" }} />
              <input
                type="text"
                className="form-control form-control-sm ps-4"
                placeholder={`Search ${title.toLowerCase()}...`}
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                style={{ borderColor: "#e2e8f0", borderRadius: "0.5rem", fontSize: "0.85rem" }}
              />
              {search && (
                <button
                  className="btn btn-link position-absolute p-0"
                  style={{ top: "50%", right: "0.75rem", transform: "translateY(-50%)", color: "#94a3b8" }}
                  onClick={() => setSearch("")}
                >
                  <i className="bi bi-x" />
                </button>
              )}
            </div>
          </div>
        )}

        {/* Table */}
        <div className="table-responsive">
          {loading ? (
            <div className="d-flex align-items-center justify-content-center py-5">
              <div className="text-center">
                <div className="spinner-border spinner-border-sm text-primary mb-2" role="status" />
                <p className="text-secondary small mb-0">Loading {title.toLowerCase()}...</p>
              </div>
            </div>
          ) : filteredRows.length === 0 ? (
            <div className="d-flex flex-column align-items-center justify-content-center py-5 text-center px-4">
              <div
                className="d-inline-flex align-items-center justify-content-center rounded-circle mb-3"
                style={{ width: 56, height: 56, backgroundColor: "#f1f5f9" }}
              >
                <i className={`bi ${icon}`} style={{ fontSize: "1.5rem", color: "#94a3b8" }} />
              </div>
              {search ? (
                <>
                  <p className="fw-medium mb-1" style={{ color: "#374151" }}>No results for &ldquo;{search}&rdquo;</p>
                  <p className="text-secondary small mb-2">Try a different search term.</p>
                  <button className="btn btn-sm btn-outline-secondary" onClick={() => setSearch("")}>Clear search</button>
                </>
              ) : (
                <>
                  <p className="fw-medium mb-1" style={{ color: "#374151" }}>No {title.toLowerCase()} yet</p>
                  <p className="text-secondary small mb-3">Get started by adding the first record.</p>
                  <button className="btn btn-sm btn-primary" onClick={openNew}>
                    <i className="bi bi-plus-lg me-1" />Add {title.replace(/s$/, "")}
                  </button>
                </>
              )}
            </div>
          ) : (
            <table className="table table-hover align-middle mb-0" style={{ fontSize: "0.875rem" }}>
              <thead>
                <tr style={{ backgroundColor: "#f8fafc", borderBottom: "1px solid #e2e8f0" }}>
                  {columns.map((c) => (
                    <th
                      key={c.key}
                      className="fw-semibold text-uppercase"
                      style={{ color: "#64748b", fontSize: "0.7rem", letterSpacing: "0.05em", padding: "0.65rem 1rem", borderBottom: "none" }}
                    >
                      {c.label}
                    </th>
                  ))}
                  <th style={{ padding: "0.65rem 1rem", borderBottom: "none", width: "80px" }} />
                </tr>
              </thead>
              <tbody style={{ borderTop: "none" }}>
                {filteredRows.map((row) => (
                  <tr
                    key={row.id}
                    style={{ borderBottom: "1px solid #f1f5f9" }}
                    className={editingId === row.id ? "table-active" : ""}
                  >
                    {columns.map((c) => (
                      <td key={c.key} style={{ padding: "0.75rem 1rem", color: "#374151" }}>
                        {renderCell(row, c)}
                      </td>
                    ))}
                    <td style={{ padding: "0.75rem 1rem" }}>
                      <div className="d-flex gap-1 justify-content-end">
                        <button
                          className="btn btn-sm"
                          style={{
                            borderRadius: "0.375rem",
                            padding: "0.25rem 0.5rem",
                            backgroundColor: editingId === row.id ? "#dbeafe" : "#f1f5f9",
                            color: editingId === row.id ? "#1d4ed8" : "#475569",
                            border: "none",
                          }}
                          title="Edit"
                          onClick={() => (editingId === row.id ? cancel() : openEdit(row))}
                        >
                          <i className={`bi ${editingId === row.id ? "bi-x" : "bi-pencil"}`} />
                        </button>
                        <button
                          className="btn btn-sm"
                          style={{
                            borderRadius: "0.375rem",
                            padding: "0.25rem 0.5rem",
                            backgroundColor: "#fff0f0",
                            color: "#dc2626",
                            border: "none",
                          }}
                          title="Delete"
                          onClick={() => remove(row.id)}
                        >
                          <i className="bi bi-trash3" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        {/* Footer */}
        {!loading && filteredRows.length > 0 && (
          <div className="px-4 py-2 border-top" style={{ backgroundColor: "#fafafa" }}>
            <span className="small text-secondary">
              {search ? `Showing ${filteredRows.length} of ${rows.length} records` : `${rows.length} total records`}
            </span>
          </div>
        )}
      </div>
    </>
  );
}
