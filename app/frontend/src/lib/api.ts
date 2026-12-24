import { touchSavedUser } from "./savedUser";
import { WRITTEN } from "./unsaved";
import { withLock } from "./withLock";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8001";

export interface User {
  id: number;
  email: string;
  full_name: string;
  /** Language of the portal, notifications and e-mails; blank until chosen. */
  language: import("./i18n").Locale | "";
  ministry: number | null;
  ministry_name: string | null;
  /** Set when the account is limited to one municipality. */
  region: number | null;
  region_code: string | null;
  region_name: string | null;
  /** What a development partner's account reads. */
  funding_source_names: string[];
  role_codes: string[];
  has_national_scope: boolean;
  is_staff: boolean;
  is_superuser: boolean;
  mfa_enabled: boolean;
  mfa_required: boolean;
  /** An administrator chose the password; the person must replace it first. */
  must_change_password: boolean;
  /** Write permissions from the server's role matrix (used to hide actions). */
  permissions: import("./permissions").Permissions;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export class ApiError extends Error {
  status: number;
  data: unknown;
  constructor(status: number, data: unknown) {
    super(`API error ${status}`);
    this.status = status;
    this.data = data;
  }
}

/*
 * Session tokens live in httpOnly cookies set by the API: JavaScript never
 * sees them, so an injected script cannot steal a session. Every request
 * therefore uses credentials: "include".
 */
const CREDENTIALS: RequestCredentials = "include";

/** Tells the page whether what was entered is now saved (see lib/unsaved). */
function written(ok: boolean) {
  window.dispatchEvent(new CustomEvent(WRITTEN, { detail: ok }));
}

/** Result of the password step (and of each 2FA step). */
export type LoginResult =
  | { kind: "signed_in"; user: User; recovery_codes?: string[]; recovery_codes_remaining?: number }
  | { kind: "mfa_required"; mfa_token: string }
  | { kind: "mfa_setup_required"; mfa_token: string };

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    credentials: CREDENTIALS,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  written(res.ok);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

function toLoginResult(data: {
  user?: User;
  mfa_required?: boolean;
  mfa_setup_required?: boolean;
  mfa_token?: string;
  recovery_codes?: string[];
  recovery_codes_remaining?: number;
}): LoginResult {
  if (data.mfa_required && data.mfa_token) return { kind: "mfa_required", mfa_token: data.mfa_token };
  if (data.mfa_setup_required && data.mfa_token)
    return { kind: "mfa_setup_required", mfa_token: data.mfa_token };
  return {
    kind: "signed_in",
    user: data.user as User,
    recovery_codes: data.recovery_codes,
    recovery_codes_remaining: data.recovery_codes_remaining,
  };
}

export async function login(email: string, password: string): Promise<LoginResult> {
  return toLoginResult(await postJson("/api/auth/login/", { email, password }));
}

/** Second login step: authenticator code or a recovery code. */
export async function verifyMfa(mfa_token: string, code: string): Promise<LoginResult> {
  return toLoginResult(await postJson("/api/auth/mfa/verify/", { mfa_token, code }));
}

/** Start 2FA enrolment (during login with mfa_token, or when signed in). */
export async function startMfaSetup(
  mfa_token?: string,
): Promise<{ secret: string; otpauth_uri: string }> {
  return postJson("/api/auth/mfa/setup/", mfa_token ? { mfa_token } : {});
}

/** Confirm enrolment with a code; returns the one-time recovery codes. */
export async function confirmMfaSetup(code: string, mfa_token?: string): Promise<LoginResult> {
  return toLoginResult(
    await postJson("/api/auth/mfa/enable/", mfa_token ? { mfa_token, code } : { code }),
  );
}

/** End the session. False when the server could not be reached. */
export async function logout(): Promise<boolean> {
  return fetch(`${API_BASE}/api/auth/logout/`, { method: "POST", credentials: CREDENTIALS }).then(
    (res) => res.ok,
    () => false,
  );
}

/*
 * Refresh tokens are single-use (rotated and revoked on use), so concurrent
 * 401s must share ONE refresh call; a second parallel refresh with the same
 * cookie would be refused and sign the user out. The lock does the same between
 * tabs, which all come back at once when a connection returns.
 *
 * False means the server refused. No answer is thrown instead: being offline
 * is not being signed out.
 */
let refreshing: Promise<boolean> | null = null;

function tryRefresh(): Promise<boolean> {
  if (!refreshing) {
    refreshing = withLock("spimis-refresh", async () => {
      const res = await fetch(`${API_BASE}/api/auth/refresh/`, {
        method: "POST",
        credentials: CREDENTIALS,
      });
      if (res.ok) touchSavedUser();
      else if (res.status >= 500) throw new ApiError(res.status, null);
      return res.ok;
    }).finally(() => {
      refreshing = null;
    });
  }
  return refreshing;
}

/** Run a request; on 401 renew the session once and retry. */
async function withRefresh(run: () => Promise<Response>): Promise<Response> {
  let res = await run();
  if (res.status === 401 && (await tryRefresh())) res = await run();
  return res;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await withRefresh(() => {
    const headers = new Headers(init.headers);
    headers.set("Content-Type", "application/json");
    return fetch(`${API_BASE}${path}`, { ...init, headers, credentials: CREDENTIALS });
  });
  if (init.method && init.method !== "GET") written(res.ok);
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

/** Multipart upload (FormData) — does NOT set Content-Type so the browser
 * adds the multipart boundary. */
export async function apiUpload<T>(
  path: string,
  formData: FormData,
  method = "POST",
): Promise<T> {
  const res = await withRefresh(() =>
    fetch(`${API_BASE}${path}`, { method, body: formData, credentials: CREDENTIALS }),
  );
  written(res.ok);
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

/** Fetch a file with the session cookie and trigger a browser download. */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const res = await withRefresh(() =>
    fetch(`${API_BASE}${path}`, { credentials: CREDENTIALS }),
  );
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
