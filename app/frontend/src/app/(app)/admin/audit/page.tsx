"use client";

import { useEffect, useState } from "react";
import { apiFetch, type Paginated } from "@/lib/api";

interface AuditLog {
  id: number;
  actor: string;
  actor_name: string;
  action: string;
  entity: string;
  entity_id: string;
  changes: Record<string, any>;
  reason: string;
  ip_address: string;
  created_at: string;
}

function formatEntity(entity: string) {
  const parts = entity.split(".");
  if (parts.length > 1) {
    return parts[1].replace(/([A-Z])/g, " $1").trim();
  }
  return entity;
}

function AuditLogChanges({ changes }: { changes: Record<string, any> }) {
  if (!changes || Object.keys(changes).length === 0) {
    return <span className="text-muted small">—</span>;
  }

  return (
    <div className="d-flex flex-column gap-2" style={{ maxHeight: "150px", overflowY: "auto" }}>
      {Object.entries(changes).map(([field, diff], i) => (
        <div
          key={i}
          className="d-flex align-items-center flex-wrap gap-2 small border rounded px-2 py-1 bg-white shadow-sm"
          style={{ fontSize: "0.8rem" }}
        >
          <span className="fw-semibold text-secondary font-monospace bg-light px-1 rounded border">
            {field}
          </span>
          {/* Role assignments: {added: [...]} or {removed: [...]} */}
          {(["added", "removed"] as const).map(
            (verb) =>
              Array.isArray(diff?.[verb]) && (
                <span key={verb}>
                  {verb}: {diff[verb].join(", ")}
                </span>
              ),
          )}
          {diff && diff.from !== undefined && (
            <span className="text-decoration-line-through text-danger px-1 rounded" style={{ background: "#fef2f2" }}>
              {diff.from === null ? "null" : String(diff.from)}
            </span>
          )}
          {diff && diff.from !== undefined && diff.to !== undefined && (
            <i className="bi bi-arrow-right text-muted" style={{ fontSize: "0.7rem" }} />
          )}
          {diff && diff.to !== undefined && (
            <span className="text-success px-1 rounded fw-medium" style={{ background: "#f0fdf4" }}>
              {diff.to === null ? "null" : String(diff.to)}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}

function getActionBadge(action: string) {
  switch (action) {
    case "create":
      return <span className="badge bg-success-subtle text-success border border-success-subtle px-2 py-1"><i className="bi bi-plus-circle me-1"></i>Create</span>;
    case "update":
      return <span className="badge bg-info-subtle text-info-emphasis border border-info-subtle px-2 py-1"><i className="bi bi-pencil-square me-1"></i>Update</span>;
    case "delete":
      return <span className="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle px-2 py-1"><i className="bi bi-trash me-1"></i>Delete</span>;
    case "restore":
      return <span className="badge bg-primary-subtle text-primary-emphasis border border-primary-subtle px-2 py-1"><i className="bi bi-arrow-counterclockwise me-1"></i>Restore</span>;
    case "hard_delete":
      return <span className="badge bg-danger-subtle text-danger border border-danger-subtle px-2 py-1"><i className="bi bi-exclamation-triangle me-1"></i>Hard Delete</span>;
    case "login":
      return <span className="badge bg-secondary-subtle text-secondary-emphasis border border-secondary-subtle px-2 py-1"><i className="bi bi-box-arrow-in-right me-1"></i>Login</span>;
    case "login_failed":
      return <span className="badge bg-danger-subtle text-danger border border-danger-subtle px-2 py-1"><i className="bi bi-shield-x me-1"></i>Login Failed</span>;
    default:
      return <span className="badge bg-secondary text-white">{action.toUpperCase()}</span>;
  }
}

export default function AuditPage() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [actionFilter, setActionFilter] = useState("");

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number>(50);
  const [totalCount, setTotalCount] = useState(0);

  const totalPages = Math.ceil(totalCount / pageSize) || 1;

  async function loadLogs(p = page) {
    try {
      setLoading(true);
      let url = `/api/audit-logs/?page=${p}&page_size=${pageSize}`;
      if (search) url += `&entity=${encodeURIComponent(search)}`;
      if (actionFilter) url += `&action=${actionFilter}`;
      
      const res = await apiFetch<Paginated<AuditLog>>(url);
      setLogs(res.results);
      setTotalCount(res.count);
    } catch {
      setError("Failed to load audit logs or you don't have permission.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setPage(1);
    loadLogs(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [actionFilter, pageSize]);

  useEffect(() => {
    loadLogs(page);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page]);

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    setPage(1);
    loadLogs(1);
  }

  function getPageNumbers(): (number | "...")[] {
    const pages: (number | "...")[] = [];
    if (totalPages <= 7) {
      for (let i = 1; i <= totalPages; i++) pages.push(i);
    } else {
      pages.push(1);
      if (page > 3) pages.push("...");
      for (let i = Math.max(2, page - 1); i <= Math.min(totalPages - 1, page + 1); i++) {
        pages.push(i);
      }
      if (page < totalPages - 2) pages.push("...");
      pages.push(totalPages);
    }
    return pages;
  }

  return (
    <div>
      <div className="d-flex align-items-center justify-content-between mb-4">
        <div>
          <h1 className="h3 fw-semibold mb-1 text-dark">System Audit Trail</h1>
          <p className="text-muted mb-0 small">Comprehensive log of all data modifications and critical system events.</p>
        </div>
      </div>

      <div className="card shadow-sm border-0 mb-4">
        <div className="card-body p-3 bg-light rounded">
          <form className="row g-2 align-items-center" onSubmit={handleSearch}>
            <div className="col-auto flex-fill">
              <div className="input-group">
                <span className="input-group-text bg-white border-end-0 text-muted">
                  <i className="bi bi-search"></i>
                </span>
                <input
                  type="text"
                  className="form-control border-start-0 ps-0"
                  placeholder="Search by entity name or ID..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
            </div>
            <div className="col-auto">
              <select
                className="form-select"
                value={actionFilter}
                onChange={(e) => setActionFilter(e.target.value)}
              >
                <option value="">All Actions</option>
                <option value="create">Create</option>
                <option value="update">Update</option>
                <option value="delete">Delete (Soft)</option>
                <option value="restore">Restore</option>
                <option value="hard_delete">Hard Delete</option>
                <option value="login">Login</option>
                <option value="login_failed">Login Failed</option>
              </select>
            </div>
            <div className="col-auto">
              <button type="submit" className="btn btn-primary px-4 fw-medium">
                Filter
              </button>
            </div>
            <div className="col-auto ms-auto d-flex align-items-center">
              <label className="me-2 small text-secondary fw-medium">Per page:</label>
              <select
                className="form-select form-select-sm"
                value={pageSize}
                onChange={(e) => setPageSize(Number(e.target.value))}
                style={{ width: "80px" }}
              >
                <option value={10}>10</option>
                <option value={50}>50</option>
                <option value={100}>100</option>
              </select>
            </div>
          </form>
        </div>
      </div>

      {error && <div className="alert alert-danger shadow-sm border-0"><i className="bi bi-exclamation-triangle-fill me-2"></i>{error}</div>}

      <div className="card shadow-sm border-0 overflow-hidden">
        <div className="table-responsive">
          <table className="table table-hover align-middle mb-0" style={{ minWidth: "1000px" }}>
            <thead className="table-light">
              <tr>
                <th className="py-3 text-secondary fw-semibold border-bottom-0" style={{ width: "12%" }}>Timestamp</th>
                <th className="py-3 text-secondary fw-semibold border-bottom-0" style={{ width: "20%" }}>Actor</th>
                <th className="py-3 text-secondary fw-semibold border-bottom-0" style={{ width: "10%" }}>Action</th>
                <th className="py-3 text-secondary fw-semibold border-bottom-0" style={{ width: "18%" }}>Entity</th>
                <th className="py-3 text-secondary fw-semibold border-bottom-0" style={{ width: "30%" }}>Modifications</th>
                <th className="py-3 text-secondary fw-semibold border-bottom-0" style={{ width: "10%" }}>Network</th>
              </tr>
            </thead>
            <tbody className="border-top-0">
              {loading ? (
                <tr>
                  <td colSpan={6} className="text-center py-5">
                    <div className="spinner-border text-primary" role="status" />
                    <div className="mt-2 text-muted small">Loading audit records...</div>
                  </td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="text-center py-5">
                    <div className="text-muted">
                      <i className="bi bi-inbox fs-1 d-block mb-3 opacity-50"></i>
                      No audit logs found matching your criteria.
                    </div>
                  </td>
                </tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.id}>
                    <td>
                      <div className="fw-medium text-dark">{new Date(log.created_at).toLocaleDateString()}</div>
                      <div className="text-muted small">{new Date(log.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</div>
                    </td>
                    <td>
                      <div className="d-flex align-items-center gap-3">
                        <div 
                          className="d-flex align-items-center justify-content-center bg-primary text-white rounded-circle shadow-sm fw-bold" 
                          style={{ width: "36px", height: "36px", fontSize: "0.85rem" }}
                        >
                          {log.actor_name ? log.actor_name.charAt(0).toUpperCase() : (log.actor ? log.actor.charAt(0).toUpperCase() : "?")}
                        </div>
                        <div>
                          <div className="fw-semibold text-dark">{log.actor_name || "System Event"}</div>
                          <div className="text-muted small">{log.actor || "—"}</div>
                        </div>
                      </div>
                    </td>
                    <td>
                      {getActionBadge(log.action)}
                    </td>
                    <td>
                      <div className="fw-semibold text-dark">{formatEntity(log.entity)}</div>
                      {log.entity_id && (
                        <div className="text-muted small d-flex align-items-center mt-1">
                          <i className="bi bi-hash me-1 opacity-75"></i>
                          <span className="font-monospace">{log.entity_id}</span>
                        </div>
                      )}
                    </td>
                    <td className="bg-light bg-opacity-50">
                      <AuditLogChanges changes={log.changes} />
                      {log.reason && (
                        <div className="small text-body-secondary mt-1">Reason: {log.reason}</div>
                      )}
                    </td>
                    <td>
                      {log.ip_address ? (
                        <div className="d-flex align-items-center text-secondary small font-monospace">
                          <i className="bi bi-globe me-2 opacity-75"></i>
                          {log.ip_address}
                        </div>
                      ) : (
                        <span className="text-muted small">—</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <div className="card-footer d-flex flex-column flex-md-row align-items-center justify-content-between py-3 px-4 bg-white border-top">
          <small className="text-secondary fw-medium mb-3 mb-md-0">
            Showing{" "}
            <strong className="text-dark">
              {totalCount === 0 ? 0 : (page - 1) * pageSize + 1}
              –
              {Math.min(page * pageSize, totalCount)}
            </strong>{" "}
            of <strong className="text-dark">{totalCount}</strong> results
          </small>

          {totalPages > 1 && (
            <nav aria-label="Audit Log pagination">
              <ul className="pagination pagination-sm mb-0 shadow-sm">
                <li className={`page-item ${page === 1 ? "disabled" : ""}`}>
                  <button
                    className="page-link"
                    onClick={() => setPage((p) => p - 1)}
                    disabled={page === 1}
                    aria-label="Previous"
                  >
                    <i className="bi bi-chevron-left" />
                  </button>
                </li>

                {getPageNumbers().map((p, i) =>
                  p === "..." ? (
                    <li key={`ellipsis-${i}`} className="page-item disabled">
                      <span className="page-link border-0">…</span>
                    </li>
                  ) : (
                    <li key={p} className={`page-item ${page === p ? "active" : ""}`}>
                      <button
                        className="page-link"
                        onClick={() => setPage(p as number)}
                      >
                        {p}
                      </button>
                    </li>
                  )
                )}

                <li className={`page-item ${page === totalPages ? "disabled" : ""}`}>
                  <button
                    className="page-link"
                    onClick={() => setPage((p) => p + 1)}
                    disabled={page === totalPages}
                    aria-label="Next"
                  >
                    <i className="bi bi-chevron-right" />
                  </button>
                </li>
              </ul>
            </nav>
          )}
        </div>
      </div>
    </div>
  );
}
