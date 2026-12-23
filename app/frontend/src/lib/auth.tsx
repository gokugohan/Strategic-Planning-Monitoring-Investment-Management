"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";

import {
  ApiError,
  apiFetch,
  confirmMfaSetup,
  login as apiLogin,
  logout as apiLogout,
  verifyMfa as apiVerifyMfa,
  type LoginResult,
  type User,
} from "./api";
import { useI18n } from "./i18n";
import { clearCachedIndicators } from "./offlineQueue";
import {
  isSignOutPending,
  readSavedUser,
  removeSavedUser,
  saveUser,
  setSignOutPending,
} from "./savedUser";

interface AuthState {
  user: User | null;
  loading: boolean;
  /** The server could not be reached; `user` is then the copy saved on this device. */
  offline: boolean;
  /** Ask the server again who is signed in. */
  recheck: () => Promise<void>;
  setUser: (user: User | null) => void;
  /** Password step. May ask for a 2FA code or 2FA enrolment instead of signing in. */
  signIn: (email: string, password: string) => Promise<LoginResult>;
  /** 2FA code (or recovery code) during login. */
  verifyMfa: (mfaToken: string, code: string) => Promise<LoginResult>;
  /** Finish mandatory 2FA enrolment during login. */
  completeMfaSetup: (mfaToken: string, code: string) => Promise<LoginResult>;
  signOut: () => Promise<void>;
}

const PATIENCE_MS = 8000;
const RETRY_MS = 30_000;

function forgetOnDevice() {
  removeSavedUser();
  // Records not yet sent stay: they belong to this person and are sent when they return.
  clearCachedIndicators().catch(() => undefined);
}

/** Who the server says is signed in: null when refused; throws when it cannot be reached. */
async function askServer(): Promise<User | null> {
  if (isSignOutPending()) {
    if (!(await apiLogout())) throw new Error("offline");
    setSignOutPending(false);
    return null;
  }
  try {
    return await apiFetch<User>("/api/auth/me/");
  } catch (err) {
    if (err instanceof ApiError && (err.status === 401 || err.status === 403)) return null;
    throw err;
  }
}

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const [offline, setOffline] = useState(false);
  const { locale, applyLocale, unsavedChoice } = useI18n();
  // Signing in or out makes the answer to an earlier question out of date.
  const turn = useRef(0);

  // The session is an httpOnly cookie we cannot read: ask the API who we are.
  const recheck = useCallback(async () => {
    const mine = ++turn.current;
    let timer: ReturnType<typeof setTimeout> | undefined;
    try {
      const me = await Promise.race([
        askServer(),
        new Promise<never>((_, reject) => {
          timer = setTimeout(() => reject(new Error("no answer")), PATIENCE_MS);
        }),
      ]);
      if (mine !== turn.current) return;
      if (me) saveUser(me);
      else forgetOnDevice();
      setUser(me);
      setOffline(false);
    } catch {
      if (mine !== turn.current) return;
      const saved = isSignOutPending() ? null : readSavedUser();
      // Keep the same object between retries so pages do not reload their data.
      setUser((u) => (u && saved && u.id === saved.id ? u : saved));
      setOffline(true);
    } finally {
      clearTimeout(timer);
      if (mine === turn.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    recheck();
    return () => {
      turn.current++;
    };
  }, [recheck]);

  // Without a connection, keep asking until it returns.
  useEffect(() => {
    if (!offline) return;
    window.addEventListener("online", recheck);
    const timer = setInterval(recheck, RETRY_MS);
    return () => {
      window.removeEventListener("online", recheck);
      clearInterval(timer);
    };
  }, [offline, recheck]);

  const adopt = useCallback((result: LoginResult) => {
    if (result.kind === "signed_in") {
      turn.current++;
      setSignOutPending(false);
      saveUser(result.user);
      setUser(result.user);
      setOffline(false);
      setLoading(false);
    }
    return result;
  }, []);

  // The language belongs to the account, so notifications and e-mails use it and
  // it follows the person to other devices. One just chosen here is saved first.
  useEffect(() => {
    if (!user || offline) return;
    if (!unsavedChoice.current && user.language) {
      if (user.language !== locale) applyLocale(user.language);
      return;
    }
    unsavedChoice.current = false;
    if (user.language === locale) return;
    setUser({ ...user, language: locale });
    apiFetch("/api/auth/me/", {
      method: "PATCH",
      body: JSON.stringify({ language: locale }),
    }).catch(() => {
      unsavedChoice.current = true; // tried again at the next change
    });
  }, [user, offline, locale, applyLocale, unsavedChoice]);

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
    turn.current++;
    // First on the device, so it holds even if the connection is lost now.
    forgetOnDevice();
    setSignOutPending(true);
    const reached = await apiLogout();
    if (reached) setSignOutPending(false);
    setOffline(!reached);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        offline,
        recheck,
        setUser,
        signIn,
        verifyMfa,
        completeMfaSetup,
        signOut,
      }}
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
