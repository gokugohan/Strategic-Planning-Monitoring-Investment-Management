"use client";

import { useEffect, useState } from "react";

import { API_BASE } from "./api";

/** Which sign-in methods the server offers. */
export interface AuthConfig {
  oidc_enabled: boolean;
  local_login_enabled: boolean;
  /** Keycloak page where people manage their password and devices. */
  account_url: string | null;
}

/** Null until the server has answered. */
export function useAuthConfig(): { config: AuthConfig | null; failed: boolean } {
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    fetch(`${API_BASE}/api/auth/config/`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status)))))
      .then((data: AuthConfig) => active && setConfig(data))
      .catch(() => active && setFailed(true));
    return () => {
      active = false;
    };
  }, []);
  return { config, failed };
}

/**
 * Go to Keycloak through the API, which keeps the login secrets and later sets
 * the httpOnly session cookies. This page never handles a token.
 */
export function startKeycloakSignIn({ next = "/dashboard", mfa = false, locale = "" } = {}) {
  const query = new URLSearchParams({ next });
  if (mfa) query.set("mfa", "1");
  if (locale) query.set("locale", locale);
  window.location.assign(`${API_BASE}/api/auth/oidc/login/?${query}`);
}
