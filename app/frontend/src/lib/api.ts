export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8001";

const ACCESS_KEY = "spimis_access";
const REFRESH_KEY = "spimis_refresh";

export interface User {
  id: number;
  email: string;
  full_name: string;
  ministry: number | null;
  ministry_name: string | null;
  role_codes: string[];
  has_national_scope: boolean;
  is_staff: boolean;
  is_superuser: boolean;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export const tokens = {
  get access() {
    return typeof window === "undefined" ? null : localStorage.getItem(ACCESS_KEY);
  },
  get refresh() {
    return typeof window === "undefined" ? null : localStorage.getItem(REFRESH_KEY);
  },
  set({ access, refresh }: { access: string; refresh?: string }) {
    localStorage.setItem(ACCESS_KEY, access);
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

export class ApiError extends Error {
  status: number;
  data: unknown;
  constructor(status: number, data: unknown) {
    super(`API error ${status}`);
    this.status = status;
    this.data = data;
  }
}

export async function login(
  email: string,
  password: string,
): Promise<{ access: string; refresh: string; user: User }> {
  const res = await fetch(`${API_BASE}/api/auth/login/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null));
  const data = await res.json();
  tokens.set({ access: data.access, refresh: data.refresh });
  return data;
}

async function tryRefresh(): Promise<boolean> {
  const refresh = tokens.refresh;
  if (!refresh) return false;
  const res = await fetch(`${API_BASE}/api/auth/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh }),
  });
  if (!res.ok) return false;
  const data = await res.json();
  tokens.set({ access: data.access, refresh: data.refresh });
  return true;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const run = async (): Promise<Response> => {
    const headers = new Headers(init.headers);
    headers.set("Content-Type", "application/json");
    if (tokens.access) headers.set("Authorization", `Bearer ${tokens.access}`);
    return fetch(`${API_BASE}${path}`, { ...init, headers });
  };

  let res = await run();
  if (res.status === 401 && (await tryRefresh())) {
    res = await run();
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

/** Multipart upload (FormData) with JWT — does NOT set Content-Type so the
 * browser adds the multipart boundary. */
export async function apiUpload<T>(
  path: string,
  formData: FormData,
  method = "POST",
): Promise<T> {
  const run = async (): Promise<Response> => {
    const headers = new Headers();
    if (tokens.access) headers.set("Authorization", `Bearer ${tokens.access}`);
    return fetch(`${API_BASE}${path}`, { method, headers, body: formData });
  };
  let res = await run();
  if (res.status === 401 && (await tryRefresh())) res = await run();
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

/** Fetch a file with JWT auth and trigger a browser download. */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const run = async (): Promise<Response> => {
    const headers = new Headers();
    if (tokens.access) headers.set("Authorization", `Bearer ${tokens.access}`);
    return fetch(`${API_BASE}${path}`, { headers });
  };
  let res = await run();
  if (res.status === 401 && (await tryRefresh())) res = await run();
  if (!res.ok) throw new ApiError(res.status, await res.text().catch(() => null));
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
