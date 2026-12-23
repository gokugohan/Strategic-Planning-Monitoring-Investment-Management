"use client";

import { useEffect, useState } from "react";

import { apiFetch, type Paginated } from "@/lib/api";
import { useAuthConfig } from "@/lib/authConfig";
import { useI18n } from "@/lib/i18n";

interface PortalUser {
  id: number;
  email: string;
  full_name: string;
  ministry: number | null;
  ministry_name: string | null;
  roles: number[];
  role_codes: string[];
  is_active: boolean;
  is_staff: boolean;
  mfa_enabled: boolean;
}

interface RoleOpt {
  id: number;
  code: string;
  name: string;
}

interface Ministry {
  id: number;
  name: string;
}

const EMPTY = {
  email: "",
  full_name: "",
  ministry: "" as number | "",
  roles: [] as number[],
  password: "",
  is_active: true,
  is_staff: false,
};

export default function AdminUsersPage() {
  const { t } = useI18n();
  const [users, setUsers] = useState<PortalUser[]>([]);
  const [roles, setRoles] = useState<RoleOpt[]>([]);
  const [ministries, setMinistries] = useState<Ministry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingId, setEditingId] = useState<number | "new" | null>(null);
  const [form, setForm] = useState({ ...EMPTY });
  const [saving, setSaving] = useState(false);
  const { config } = useAuthConfig();
  // Passwords and 2FA devices are only edited here while Django owns them.
  const localLogin = config?.local_login_enabled ?? false;

  async function resetMfa(u: PortalUser) {
    if (
      !window.confirm(
        `Reset two-factor authentication for ${u.email}?\n\n` +
          "Use this only after confirming their identity (e.g. lost phone). " +
          "All their sessions end; they set up 2FA again at next sign-in if it is required for their role.",
      )
    )
      return;
    await apiFetch(`/api/portal/users/${u.id}/mfa-reset/`, { method: "POST" });
    await loadUsers();
  }

  async function loadUsers() {
    const data = await apiFetch<Paginated<PortalUser>>("/api/portal/users/?page_size=200");
    setUsers(data.results);
  }

  useEffect(() => {
    Promise.all([
      loadUsers(),
      apiFetch<Paginated<RoleOpt>>("/api/portal/roles/?page_size=100").then((d) =>
        setRoles(d.results),
      ),
      apiFetch<Paginated<Ministry>>("/api/ministries/?page_size=100").then((d) =>
        setMinistries(d.results),
      ),
    ])
      .catch(() => setError("Failed to load (admin access required)."))
      .finally(() => setLoading(false));
  }, []);

  function openNew() {
    setForm({ ...EMPTY });
    setEditingId("new");
    setError("");
  }

  function openEdit(u: PortalUser) {
    setForm({
      email: u.email,
      full_name: u.full_name,
      ministry: u.ministry ?? "",
      roles: u.roles,
      password: "",
      is_active: u.is_active,
      is_staff: u.is_staff,
    });
    setEditingId(u.id);
    setError("");
  }

  function toggleRole(id: number) {
    setForm((f) => ({
      ...f,
      roles: f.roles.includes(id) ? f.roles.filter((r) => r !== id) : [...f.roles, id],
    }));
  }

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    const body: Record<string, unknown> = {
      email: form.email,
      full_name: form.full_name,
      ministry: form.ministry === "" ? null : form.ministry,
      roles: form.roles,
      is_active: form.is_active,
      is_staff: form.is_staff,
    };
    if (form.password) body.password = form.password;
    try {
      if (editingId === "new") {
        await apiFetch("/api/portal/users/", { method: "POST", body: JSON.stringify(body) });
      } else {
        await apiFetch(`/api/portal/users/${editingId}/`, {
          method: "PATCH",
          body: JSON.stringify(body),
        });
      }
      setEditingId(null);
      await loadUsers();
    } catch {
      setError("Save failed (email must be unique; password required for new users).");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      <div className="d-flex align-items-center justify-content-between mb-3">
        <h1 className="h4 fw-semibold mb-0">
          <i className="bi bi-people me-2" />
          {t("nav.adminUsers")}
        </h1>
        <button className="btn btn-primary" onClick={openNew}>
          <i className="bi bi-plus-lg me-1" />
          New user
        </button>
      </div>

      {error && <div className="alert alert-danger py-2 small">{error}</div>}

      {editingId !== null && (
        <form onSubmit={save} className="card mb-4">
          <div className="card-header bg-light fw-semibold">
            {editingId === "new" ? "Create user" : "Edit user"}
          </div>
          <div className="card-body">
            <div className="row g-3">
              <div className="col-12 col-md-6">
                <label className="form-label">Email</label>
                <input
                  type="email"
                  required
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  className="form-control"
                />
              </div>
              <div className="col-12 col-md-6">
                <label className="form-label">Full name</label>
                <input
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  className="form-control"
                />
              </div>
              <div className="col-12 col-md-6">
                <label className="form-label">Ministry</label>
                <select
                  value={form.ministry}
                  onChange={(e) =>
                    setForm({ ...form, ministry: e.target.value ? Number(e.target.value) : "" })
                  }
                  className="form-select"
                >
                  <option value="">—</option>
                  {ministries.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </div>
              {localLogin ? (
              <div className="col-12 col-md-6">
                <label className="form-label">
                  Password{" "}
                  {editingId !== "new" && (
                    <span className="text-secondary small">(leave blank to keep)</span>
                  )}
                </label>
                <input
                  type="password"
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                  className="form-control"
                />
              </div>
              ) : (
                <div className="col-12 small text-body-secondary">
                  Passwords and two-factor devices are managed in Keycloak. A new user also needs a Keycloak account
                  with the same, verified e-mail address.
                </div>
              )}
              <div className="col-12">
                <label className="form-label">Roles</label>
                <div className="d-flex flex-wrap gap-3">
                  {roles.map((r) => (
                    <div key={r.id} className="form-check">
                      <input
                        className="form-check-input"
                        type="checkbox"
                        id={`role-${r.id}`}
                        checked={form.roles.includes(r.id)}
                        onChange={() => toggleRole(r.id)}
                      />
                      <label className="form-check-label small" htmlFor={`role-${r.id}`}>
                        {r.code}
                      </label>
                    </div>
                  ))}
                </div>
              </div>
              <div className="col-12 d-flex gap-4">
                <div className="form-check">
                  <input
                    className="form-check-input"
                    type="checkbox"
                    id="is_active"
                    checked={form.is_active}
                    onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                  />
                  <label className="form-check-label" htmlFor="is_active">
                    Active
                  </label>
                </div>
                <div className="form-check">
                  <input
                    className="form-check-input"
                    type="checkbox"
                    id="is_staff"
                    checked={form.is_staff}
                    onChange={(e) => setForm({ ...form, is_staff: e.target.checked })}
                  />
                  <label className="form-check-label" htmlFor="is_staff">
                    Staff (Django admin access)
                  </label>
                </div>
              </div>
              <div className="col-12 d-flex gap-2">
                <button type="submit" disabled={saving} className="btn btn-primary">
                  {saving ? t("common.loading") : t("common.save")}
                </button>
                <button
                  type="button"
                  className="btn btn-outline-secondary"
                  onClick={() => setEditingId(null)}
                >
                  {t("common.cancel")}
                </button>
              </div>
            </div>
          </div>
        </form>
      )}

      <div className="card">
        {loading ? (
          <div className="card-body text-secondary small">{t("common.loading")}</div>
        ) : (
          <div className="table-responsive">
            <table className="table table-hover align-middle mb-0">
              <thead className="table-light">
                <tr>
                  <th>Email</th>
                  <th>Name</th>
                  <th>Ministry</th>
                  <th>Roles</th>
                  <th>Active</th>
                  <th>2FA</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="fw-medium">{u.email}</td>
                    <td>{u.full_name || "—"}</td>
                    <td className="text-secondary">{u.ministry_name ?? "—"}</td>
                    <td>
                      {u.role_codes.map((c) => (
                        <span key={c} className="badge bg-secondary me-1 mb-1">
                          {c}
                        </span>
                      ))}
                    </td>
                    <td>
                      {u.is_active ? (
                        <span className="badge bg-success">yes</span>
                      ) : (
                        <span className="badge bg-secondary">no</span>
                      )}
                    </td>
                    <td>
                      {u.mfa_enabled ? (
                        <span className="badge bg-success">on</span>
                      ) : (
                        <span className="badge bg-light text-secondary border">off</span>
                      )}
                    </td>
                    <td className="text-nowrap">
                      <button
                        className="btn btn-sm btn-outline-primary"
                        onClick={() => openEdit(u)}
                        title="Edit"
                      >
                        <i className="bi bi-pencil" />
                      </button>
                      {localLogin && u.mfa_enabled && (
                        <button
                          className="btn btn-sm btn-outline-warning ms-1"
                          onClick={() => resetMfa(u)}
                          title="Reset two-factor authentication"
                        >
                          <i className="bi bi-shield-x" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
