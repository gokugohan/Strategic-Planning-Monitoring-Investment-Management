import { ApiError } from "./api";

/** Translation key for a refused proposal request, or ``fallback``. */
export function proposalErrorKey(e: unknown, fallback: string): string {
  if (!(e instanceof ApiError)) return fallback;
  if (e.status === 409) return "proposals.error.locked";
  if (e.status === 403) return "proposals.error.not_allowed";
  const code = (e.data as { code?: unknown } | null)?.code;
  // A list is a problem with the "code" field; a word is the workflow's reason.
  if (Array.isArray(code)) {
    return String(code[0]).includes("exists")
      ? "proposals.error.codeUsed"
      : "proposals.error.codeInvalid";
  }
  if (code === "maker") return "proposals.otherReviewer";
  if (code === "invalid_step" || code === "not_allowed" || code === "comment_required") {
    return `proposals.error.${code}`;
  }
  return fallback;
}
