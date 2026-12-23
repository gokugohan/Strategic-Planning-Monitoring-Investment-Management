"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface RecycleBinItem {
  id: number;
  entity_type: string;
  entity_model: string;
  display_name: string;
  deleted_at: string;
  deleted_by: string;
  deleted_by_email: string;
}

export default function RecycleBinPage() {
  const [items, setItems] = useState<RecycleBinItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [entityFilter, setEntityFilter] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);

  async function loadItems() {
    try {
      let url = "/api/recycle-bin/";
      if (entityFilter) url += `?entity=${encodeURIComponent(entityFilter)}`;
      const res = await apiFetch<{ count: number; results: RecycleBinItem[] }>(url);
      setItems(res.results);
    } catch {
      setError("Failed to load recycle bin or you don't have permission.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadItems();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [entityFilter]);

  async function restoreItem(item: RecycleBinItem) {
    if (!confirm(`Restore ${item.entity_type} "${item.display_name}"?`)) return;
    setBusyId(item.id);
    setError("");
    try {
      await apiFetch("/api/recycle-bin/restore/", {
        method: "POST",
        body: JSON.stringify({ entity_model: item.entity_model, id: item.id }),
      });
      await loadItems();
    } catch (e: any) {
      setError(e.message || "Failed to restore item.");
    } finally {
      setBusyId(null);
    }
  }

  async function hardDeleteItem(item: RecycleBinItem) {
    if (!confirm(`PERMANENTLY DELETE ${item.entity_type} "${item.display_name}"? This cannot be undone.`)) return;
    setBusyId(item.id);
    setError("");
    try {
      await apiFetch("/api/recycle-bin/hard-delete/", {
        method: "POST",
        body: JSON.stringify({ entity_model: item.entity_model, id: item.id }),
      });
      await loadItems();
    } catch (e: any) {
      setError(e.message || "Failed to delete item. You must be a superuser.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div>
      <div className="d-flex align-items-center justify-content-between mb-4">
        <h1 className="h3 fw-semibold mb-0">Recycle Bin</h1>
      </div>

      <div className="card shadow-sm border-0 mb-4">
        <div className="card-body p-3">
          <div className="row g-2 align-items-center">
            <div className="col-auto">
              <label className="col-form-label text-muted small">Filter by Entity Type:</label>
            </div>
            <div className="col-auto">
              <select
                className="form-select"
                value={entityFilter}
                onChange={(e) => setEntityFilter(e.target.value)}
              >
                <option value="">All Entities</option>
                <option value="Ministry">Ministry</option>
                <option value="Project Proposal">Project Proposal</option>
                <option value="Strategic Goal">Strategic Goal</option>
                <option value="Program">Program</option>
                <option value="Indicator">Indicator</option>
                <option value="Role">Role</option>
              </select>
            </div>
          </div>
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      <div className="card shadow-sm border-0">
        <div className="table-responsive">
          <table className="table table-hover align-middle mb-0">
            <thead className="table-light">
              <tr>
                <th>Entity Type</th>
                <th>Name / Details</th>
                <th>Deleted On</th>
                <th>Deleted By</th>
                <th className="text-end">Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={5} className="text-center py-4">
                    <div className="spinner-border text-primary" />
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={5} className="text-center py-4 text-muted">
                    Recycle bin is empty.
                  </td>
                </tr>
              ) : (
                items.map((item) => (
                  <tr key={`${item.entity_model}-${item.id}`}>
                    <td>
                      <span className="badge bg-secondary rounded-pill fw-normal">
                        {item.entity_type}
                      </span>
                    </td>
                    <td>
                      <div className="fw-medium">{item.display_name}</div>
                      <div className="text-muted small">ID: {item.id}</div>
                    </td>
                    <td className="text-muted small">
                      {item.deleted_at ? new Date(item.deleted_at).toLocaleString() : "Unknown"}
                    </td>
                    <td>
                      <div className="fw-medium">{item.deleted_by || "System"}</div>
                      <div className="text-muted small">{item.deleted_by_email}</div>
                    </td>
                    <td className="text-end">
                      <button
                        className="btn btn-sm btn-outline-primary me-2"
                        disabled={busyId === item.id}
                        onClick={() => restoreItem(item)}
                      >
                        <i className="bi bi-arrow-counterclockwise me-1"></i>
                        Restore
                      </button>
                      <button
                        className="btn btn-sm btn-outline-danger"
                        disabled={busyId === item.id}
                        onClick={() => hardDeleteItem(item)}
                      >
                        <i className="bi bi-trash3"></i>
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
