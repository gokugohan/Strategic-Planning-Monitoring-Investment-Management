"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import {
  apiFetch,
  confirmMfaSetup,
  login as apiLogin,
  logout as apiLogout,
  verifyMfa as apiVerifyMfa,
  type LoginResult,
  type User,
} from "./api";

interface AuthState {
  user: User | null;
  loading: boolean;
  setUser: (user: User | null) => void;
  /** Password step. May ask for a 2FA code or 2FA enrolment instead of signing in. */
  signIn: (email: string, password: string) => Promise<LoginResult>;
  /** 2FA code (or recovery code) during login. */
  verifyMfa: (mfaToken: string, code: string) => Promise<LoginResult>;
  /** Finish mandatory 2FA enrolment during login. */
  completeMfaSetup: (mfaToken: string, code: string) => Promise<LoginResult>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  // The session is an httpOnly cookie we cannot read: ask the API who we are.
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const me = await apiFetch<User>("/api/auth/me/");
        if (active) setUser(me);
      } catch {
        if (active) setUser(null);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const adopt = useCallback((result: LoginResult) => {
    if (result.kind === "signed_in") setUser(result.user);
    return result;
  }, []);

  const signIn = useCallback(
    async (email: string, password: string) => adopt(await apiLogin(email, password)),
    [adopt],
  );

  const verifyMfa = useCallback(
    async (mfaToken: string, code: string) => adopt(await apiVerifyMfa(mfaToken, code)),
    [adopt],
  );

  const completeMfaSetup = useCallback(
    async (mfaToken: string, code: string) => adopt(await confirmMfaSetup(code, mfaToken)),
    [adopt],
  );

  const signOut = useCallback(async () => {
    await apiLogout();
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, loading, setUser, signIn, verifyMfa, completeMfaSetup, signOut }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
