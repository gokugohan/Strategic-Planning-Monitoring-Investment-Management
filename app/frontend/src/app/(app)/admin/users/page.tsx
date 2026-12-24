"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Confirm, Modal } from "@/components/Modal";
import { LoadFailed } from "@/components/LoadFailed";
import { Pager } from "@/components/Pager";
import { SortTh, type Sort } from "@/components/SortTh";
import { apiFetch, type Paginated } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";

interface PortalUser {
  id: number;
  email: string;
  full_name: string;
  ministry: number | null;
  ministry_name: string | null;
  region: number | null;
  region_name: string | null;
  funding_sources: number[];
  roles: number[];
  role_codes: string[];
  is_active: boolean;
  is_staff: boolean;
  mfa_enabled: boolean;
}
interface Role {
  id: number;
  code: string;
}
interface Named {
  id: number;
  name: string;
}

const PAGE_SIZE = 50;
const EMPTY = {
  id: 0,
  email: "",
  full_name: "",
  ministry: "",
  region: "",
  funding_sources: [] as number[],
  roles: [] as number[],
  password: "",
  is_active: true,
  is_staff: false,
};

export default function AdminUsersPage() {
  const { t } = useI18n();
  const { user: me } = useAuth();
  const [data, setData] = useState<Paginated<PortalUser> | null>(null);
  const [roles, setRoles] = useState<Role[]>([]);
  const [ministries, setMinistries] = useState<Named[]>([]);
  const [municipalities, setMunicipalities] = useState<Named[]>([]);
  const [sources, setSources] = useState<Named[]>([]);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({ search: "", ministry: "", is_active: "" });
  const [sort, setSort] = useState<Sort>("");
  const [failed, setFailed] = useState(false);
  const [form, setForm] = useState<typeof EMPTY | null>(null);
  const [resetting, setResetting] = useState<PortalUser | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const query = new URLSearchParams(filters).toString();
  const load = useCallback(async () => {
    setFailed(false);
    try {
      setData(
        await apiFetch<Paginated<PortalUser>>(
          `/api/portal/users/?ordering=${sort || "email"}&page=${page}&page_size=${PAGE_SIZE}&${query}`,
        ),
      );
    } catch {
      setFailed(true);
    }
  }, [page, query, sort]);

  useEffect(() => {
    const wait = setTimeout(load, 250); // one request after typing, not one per letter
    return () => clearTimeout(wait);
  }, [load]);

  const loadChoices = useCallback(() => {
    Promise.all([
      apiFetch<Paginated<Role>>("/api/portal/roles/?page_size=100").then((d) => setRoles(d.results)),
      apiFetch<Paginated<Named>>("/api/portal/ministries/?page_size=200").then((d) => setMinistries(d.results)),
      apiFetch<Paginated<Named>>("/api/portal/municipalities/?page_size=200").then((d) => setMunicipalities(d.results)),
      apiFetch<Paginated<Named>>("/api/portal/funding-sources/?page_size=200").then((d) => setSources(d.results)),
    ]).catch(() => setFailed(true));
  }, []);
  useEffect(() => {
    loadChoices();
  }, [loadChoices]);

  const sortBy = (next: Sort) => {
    setSort(next);
    setPage(1);
  };
  const filter = (change: Partial<typeof filters>) => {
    setFilters({ ...filters, ...change });
    setPage(1);
  };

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
    if (!form) return;
    const { id, password, ministry, region, ...rest } = form;
    const body = {
      ...rest,
      ministry: ministry ? Number(ministry) : null,
      region: region ? Number(region) : null,
      // A source kept without the role would silently apply when it is given back.
      funding_sources: isPartner(rest.roles) ? rest.funding_sources : [],
      ...(password && { password }),
    };
    run(
      () =>
        apiFetch(id ? `/api/portal/users/${id}/` : "/api/portal/users/", {
          method: id ? "PATCH" : "POST",
          body: JSON.stringify(body),
        }),
      () => setForm(null),
    );
  }

  const partnerRole = roles.find((r) => r.code === "donor_viewer")?.id;
  const isPartner = (ids: number[]) => partnerRole !== undefined && ids.includes(partnerRole);
  const toggled = (ids: number[], id: number) => (ids.includes(id) ? ids.filter((i) => i !== id) : [...ids, id]);

  const openForm = (u?: PortalUser) => {
    setError("");
    setForm(
      u
        ? {
            id: u.id,
            email: u.email,
            full_name: u.full_name,
            ministry: u.ministry ? String(u.ministry) : "",
            region: u.region ? String(u.region) : "",
            funding_sources: u.funding_sources,
            roles: u.roles,
            password: "",
            is_active: u.is_active,
            is_staff: u.is_staff,
          }
        : EMPTY,
    );
  };

  return (
    <div>
      <div className="d-flex flex-wrap align-items-start justify-content-between gap-2 mb-3">
        <h1 className="h3 mb-0">{t("nav.adminUsers")}</h1>
        <button type="button" className="btn btn-primary" onClick={() => openForm()}>
          <i className="bi bi-plus-lg me-1" aria-hidden />
          {t("New user")}
        </button>
      </div>

      <div className="row g-2 mb-3">
        <div className="col-12 col-md-5">
          <label className="form-label" htmlFor="user-search">{t("Name or e-mail")}</label>
          <input
            id="user-search"
            type="search"
            className="form-control"
            value={filters.search}
            onChange={(e) => filter({ search: e.target.value })}
          />
        </div>
        <div className="col-7 col-md-4">
          <label className="form-label" htmlFor="user-ministry">{t("c.ministry")}</label>
          <select
            id="user-ministry"
            className="form-select"
            value={filters.ministry}
            onChange={(e) => filter({ ministry: e.target.value })}
          >
            <option value="">{t("c.allMinistries")}</option>
            {ministries.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
        </div>
        <div className="col-5 col-md-3">
          <label className="form-label" htmlFor="user-active">{t("c.status")}</label>
          <select
            id="user-active"
            className="form-select"
            value={filters.is_active}
            onChange={(e) => filter({ is_active: e.target.value })}
          >
            <option value="">{t("c.all")}</option>
            <option value="true">{t("c.active")}</option>
            <option value="false">{t("c.inactive")}</option>
          </select>
        </div>
      </div>

      {failed && <LoadFailed onRetry={() => { load(); loadChoices(); }} />}
      <div className="card">
        {!data && !failed && <div className="card-body text-secondary">{t("c.loading")}</div>}
        {data?.count === 0 && <div className="card-body text-secondary">{t("c.nothingFound")}</div>}
        {!!data?.count && (
          <>
            <div className="table-responsive">
              <table className="table align-middle mb-0">
                <thead>
                  <tr>
                    <SortTh by="full_name" sort={sort} onSort={sortBy}>{t("c.name")}</SortTh>
                    <SortTh by="ministry__name" sort={sort} onSort={sortBy}>{t("c.ministry")}</SortTh>
                    <th>{t("c.roles")}</th>
                    <SortTh by="is_active" sort={sort} onSort={sortBy}>{t("c.status")}</SortTh>
                    <th>{t("Two-step sign-in")}</th>
                    <th className="text-end">{t("c.actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((u) => (
                    <tr key={u.id}>
                      <td>
                        <div className="fw-medium">{u.full_name || "—"}</div>
                        <div className="small text-secondary">{u.email}</div>
                      </td>
                      <td>
                        {u.ministry_name ?? "—"}
                        {u.region_name && <div className="small text-secondary">{t("Only {region}", { region: u.region_name })}</div>}
                      </td>
                      <td>
                        {u.role_codes.map((code) => t(`role.${code}`)).join(", ") || "—"}
                        {u.role_codes.includes("donor_viewer") && (
                          u.funding_sources.length ? (
                            <div className="small text-secondary">
                              {sources.filter((s) => u.funding_sources.includes(s.id)).map((s) => s.name).join(", ")}
                            </div>
                          ) : (
                            <div className="small text-warning-emphasis">
                              <i className="bi bi-exclamation-triangle me-1" aria-hidden />
                              {t("No funding source: sees no partner data")}
                            </div>
                          )
                        )}
                      </td>
                      <td>
                        <span className={`badge ${u.is_active ? "badge-soft-success" : "badge-soft-secondary"}`}>
                          {t(u.is_active ? "c.active" : "c.inactive")}
                        </span>
                      </td>
                      <td>{t(u.mfa_enabled ? "On" : "Off")}</td>
                      <td className="text-end text-nowrap">
                        {u.mfa_enabled && (
                          <button
                            type="button"
                            className="btn btn-sm btn-outline-secondary me-1"
                            onClick={() => {
                              setError("");
                              setResetting(u);
                            }}
                          >
                            {t("Reset two-step sign-in")}
                          </button>
                        )}
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-secondary"
                          aria-label={`${t("c.edit")}: ${u.email}`}
                          onClick={() => openForm(u)}
                        >
                          <i className="bi bi-pencil" aria-hidden />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="card-footer">
              <Pager page={page} pageSize={PAGE_SIZE} total={data.count} onPage={setPage} />
            </div>
          </>
        )}
      </div>

      {form && (
        <Modal title={t(form.id ? "Edit user" : "New user")} onClose={() => setForm(null)}>
          <form onSubmit={save}>
            <div className="mb-3">
              <label className="form-label" htmlFor="user-email">{t("E-mail")}</label>
              <input
                id="user-email"
                type="email"
                required
                className="form-control"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>
            <div className="mb-3">
              <label className="form-label" htmlFor="user-name">{t("Full name")}</label>
              <input
                id="user-name"
                required
                className="form-control"
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              />
            </div>
            <div className="mb-3">
              <label className="form-label" htmlFor="user-form-ministry">{t("c.ministry")}</label>
              <select
                id="user-form-ministry"
                className="form-select"
                value={form.ministry}
                onChange={(e) => setForm({ ...form, ministry: e.target.value })}
              >
                <option value="">{t("c.none")}</option>
                {ministries.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
              </select>
            </div>
            <fieldset className="mb-3">
              <legend className="form-label fs-6">{t("c.roles")}</legend>
              {roles.map((r) => (
                <div key={r.id} className="form-check">
                  <input
                    id={`role-${r.id}`}
                    type="checkbox"
                    className="form-check-input"
                    checked={form.roles.includes(r.id)}
                    onChange={() => setForm({ ...form, roles: toggled(form.roles, r.id) })}
                  />
                  <label className="form-check-label" htmlFor={`role-${r.id}`}>{t(`role.${r.code}`)}</label>
                </div>
              ))}
            </fieldset>
            {isPartner(form.roles) && (
              <fieldset className="mb-3" aria-describedby="user-sources-help">
                <legend className="form-label fs-6">{t("Funding sources")}</legend>
                {sources.map((s) => (
                  <div key={s.id} className="form-check">
                    <input
                      id={`source-${s.id}`}
                      type="checkbox"
                      className="form-check-input"
                      checked={form.funding_sources.includes(s.id)}
                      onChange={() => setForm({ ...form, funding_sources: toggled(form.funding_sources, s.id) })}
                    />
                    <label className="form-check-label" htmlFor={`source-${s.id}`}>{s.name}</label>
                  </div>
                ))}
                <div id="user-sources-help" className="form-text">
                  {t("A development partner sees only what these sources fund. Without one it sees no partner data.")}
                </div>
              </fieldset>
            )}
            <div className="mb-3">
              <label className="form-label" htmlFor="user-form-region">{t("Limited to municipality")}</label>
              <select
                id="user-form-region"
                className="form-select"
                aria-describedby="user-region-help"
                value={form.region}
                onChange={(e) => setForm({ ...form, region: e.target.value })}
              >
                <option value="">{t("No limit")}</option>
                {municipalities.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
              </select>
              <div id="user-region-help" className="form-text">
                {t("The person sees and changes only projects, budget and values of this municipality. National plans can be read but not changed. Does not apply to system administrators.")}
              </div>
            </div>
            <div className="mb-3">
              <label className="form-label" htmlFor="user-password">
                {t(form.id ? "New password (empty: no change)" : "First password")}
              </label>
              <input
                id="user-password"
                type="password"
                autoComplete="new-password"
                minLength={12}
                required={!form.id}
                className="form-control"
                aria-describedby="user-password-help"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
              <div id="user-password-help" className="form-text">
                {t("At least 12 characters. The person must choose their own password at the next sign-in.")}
              </div>
            </div>
            <div className="form-check">
              <input
                id="user-is-active"
                type="checkbox"
                className="form-check-input"
                checked={form.is_active}
                onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
              />
              <label className="form-check-label" htmlFor="user-is-active">{t("May sign in")}</label>
            </div>
            {me?.is_superuser && (
              <div className="form-check">
                <input
                  id="user-is-staff"
                  type="checkbox"
                  className="form-check-input"
                  checked={form.is_staff}
                  onChange={(e) => setForm({ ...form, is_staff: e.target.checked })}
                />
                <label className="form-check-label" htmlFor="user-is-staff">
                  {t("May open the administration console")}
                </label>
              </div>
            )}
            {error && <div className="alert alert-danger py-2 mt-3 mb-0" role="alert">{error}</div>}
            <div className="d-flex justify-content-end gap-2 mt-3">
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

      {resetting && (
        <Confirm
          title={t("Reset two-step sign-in for {name}?", { name: resetting.email })}
          action={t("Reset two-step sign-in")}
          danger
          busy={busy}
          error={error}
          onConfirm={() =>
            run(
              () => apiFetch(`/api/portal/users/${resetting.id}/mfa-reset/`, { method: "POST" }),
              () => setResetting(null),
            )
          }
          onClose={() => setResetting(null)}
        >
          <p className="mb-0">
            {t("Do this only after you have confirmed who is asking, for example when a phone is lost. The person is signed out everywhere.")}
          </p>
        </Confirm>
      )}
    </div>
  );
}
