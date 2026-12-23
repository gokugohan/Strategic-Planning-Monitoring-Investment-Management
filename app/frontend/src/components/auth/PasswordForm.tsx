"use client";

import { useState, type FormEvent } from "react";

import { ApiError, apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

/** Change one's own password. */
export function PasswordForm({ onChanged }: { onChanged: () => void }) {
  const { t } = useI18n();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (next !== repeat) {
      setError(t("account.noMatch"));
      return;
    }
    setSaving(true);
    setError("");
    try {
      await apiFetch("/api/auth/password/change/", {
        method: "POST",
        body: JSON.stringify({ old_password: current, new_password: next }),
      });
      setCurrent("");
      setNext("");
      setRepeat("");
      onChanged();
    } catch (err) {
      const data = (err instanceof ApiError ? err.data : null) as Record<string, unknown> | null;
      setError(
        t(
          err instanceof ApiError && err.status === 429
            ? "login.locked"
            : data?.old_password
            ? "account.wrongPassword"
            : data?.new_password
              ? "account.weakPassword"
              : "c.saveFailed",
        ),
      );
    } finally {
      setSaving(false);
    }
  }

  const field = (
    id: string,
    label: string,
    value: string,
    set: (v: string) => void,
    autoComplete: string,
    help?: string,
  ) => (
    <div className="mb-3">
      <label className="form-label" htmlFor={id}>
        {label}
      </label>
      <input
        id={id}
        type="password"
        className="form-control"
        required
        minLength={autoComplete === "new-password" ? 12 : undefined}
        autoComplete={autoComplete}
        aria-describedby={help ? `${id}-help` : undefined}
        value={value}
        onChange={(e) => set(e.target.value)}
      />
      {help && (
        <div id={`${id}-help`} className="form-text">
          {help}
        </div>
      )}
    </div>
  );

  return (
    <form onSubmit={submit}>
      {field("pw-current", t("account.currentPassword"), current, setCurrent, "current-password")}
      {field("pw-new", t("account.newPassword"), next, setNext, "new-password", t("account.passwordRule"))}
      {field("pw-repeat", t("account.repeatPassword"), repeat, setRepeat, "new-password")}
      {error && (
        <div className="alert alert-danger py-2 small" role="alert">
          {error}
        </div>
      )}
      <button type="submit" className="btn btn-primary" disabled={saving}>
        {saving ? t("c.saving") : t("account.changePassword")}
      </button>
    </form>
  );
}
