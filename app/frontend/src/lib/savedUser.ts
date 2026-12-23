import type { User } from "./api";

/*
 * The last signed-in person, kept on the device so data collection can open
 * without a connection. This is a display copy, not a sign-in: the session is
 * an httpOnly cookie, and the server checks it before accepting anything.
 */

const KEY = "spimis_offline_user";
const SIGN_OUT_KEY = "spimis_sign_out_pending";
/** Same as the server's REFRESH_TOKEN_LIFETIME. */
const MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;

interface Saved {
  user: User;
  at: number;
}

export function saveUser(user: User): void {
  // Offline needs neither the e-mail address nor administrator access.
  const copy: User = { ...user, email: "", is_staff: false, is_superuser: false };
  try {
    localStorage.setItem(KEY, JSON.stringify({ user: copy, at: Date.now() } satisfies Saved));
  } catch {
    // Storage full or blocked: only offline opening is lost.
  }
}

/** The saved person, or null when there is none or the copy is over 7 days old. */
export function readSavedUser(): User | null {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "null") as Saved | null;
    if (!saved) return null;
    const age = Date.now() - saved.at;
    // A negative age means the device clock was set back.
    if (age >= 0 && age < MAX_AGE_MS) return saved.user;
    localStorage.removeItem(KEY);
  } catch {
    // Unreadable copy: treat as none.
  }
  return null;
}

export function removeSavedUser(): void {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // Nothing stored.
  }
}

/** The session was renewed: the 7 days start again. */
export function touchSavedUser(): void {
  const user = readSavedUser();
  if (user) saveUser(user);
}

/*
 * Signing out without a connection cannot end the session on the server. This
 * mark makes the next contact end it before anything else.
 */
export function setSignOutPending(pending: boolean): void {
  try {
    if (pending) localStorage.setItem(SIGN_OUT_KEY, "1");
    else localStorage.removeItem(SIGN_OUT_KEY);
  } catch {
    // Storage blocked: nothing was saved for offline use either.
  }
}

export function isSignOutPending(): boolean {
  try {
    return localStorage.getItem(SIGN_OUT_KEY) === "1";
  } catch {
    return false;
  }
}
