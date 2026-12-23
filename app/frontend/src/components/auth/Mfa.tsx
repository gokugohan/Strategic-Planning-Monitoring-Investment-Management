"use client";

/*
 * Two-factor authentication building blocks, shared by the login page and the
 * account page: code entry, QR enrolment, and the one-time recovery-code list.
 */

import qrcode from "qrcode-generator";
import { useMemo, useState, type FormEvent } from "react";

import { ApiError } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

const inputStyle = { borderColor: "#cbd5e1", color: "#334155", borderRadius: "0.5rem" };
const primaryBtn = { backgroundColor: "#0f172a", color: "#ffffff" };

/** Turn an API error into a message for the user. */
export function mfaErrorMessage(err: unknown, t: (k: string) => string): string {
  if (err instanceof ApiError) {
    const data = err.data as { detail?: string; code?: string[] } | null;
    if (err.status === 429) return data?.detail ?? t("login.locked");
    if (err.status === 401) return t("mfa.expired");
    if (data?.code?.length) return t("mfa.invalidCode");
    if (data?.detail) return data.detail;
  }
  return t("mfa.invalidCode");
}

export function ErrorAlert({ message }: { message: string }) {
  if (!message) return null;
  return (
    <div
      className="alert py-2 small mb-3 border-0 rounded-3"
      role="alert"
      style={{ backgroundColor: "#fef2f2", color: "#991b1b" }}
    >
      <i className="bi bi-exclamation-circle me-2" />
      {message}
    </div>
  );
}

function SubmitButton({ busy, label }: { busy: boolean; label: string }) {
  const { t } = useI18n();
  return (
    <button
      type="submit"
      disabled={busy}
      className="btn btn-lg w-100 shadow-sm py-3 fw-semibold border-0 rounded-3"
      style={primaryBtn}
    >
      {busy && <span className="spinner-border spinner-border-sm me-2" aria-hidden="true" />}
      {busy ? t("common.loading") : label}
    </button>
  );
}

/** 6-digit authenticator code, with a switch to enter a recovery code instead. */
export function MfaCodeForm({
  onSubmit,
  error,
  busy,
  allowRecovery = true,
  submitLabel,
}: {
  onSubmit: (code: string) => void;
  error: string;
  busy: boolean;
  allowRecovery?: boolean;
  submitLabel?: string;
}) {
  const { t } = useI18n();
  const [code, setCode] = useState("");
  const [recovery, setRecovery] = useState(false);

  function submit(e: FormEvent) {
    e.preventDefault();
    onSubmit(code.trim());
  }

  return (
    <form onSubmit={submit}>
      <div className="form-floating mb-3">
        <input
          key={recovery ? "recovery" : "totp"}
          autoFocus
          required
          className="form-control text-center fs-4"
          id="mfaCode"
          value={code}
          onChange={(e) =>
            setCode(recovery ? e.target.value : e.target.value.replace(/\D/g, "").slice(0, 6))
          }
          placeholder={recovery ? t("mfa.recoveryLabel") : t("mfa.codeLabel")}
          inputMode={recovery ? "text" : "numeric"}
          autoComplete="one-time-code"
          pattern={recovery ? undefined : "\\d{6}"}
          maxLength={recovery ? 11 : 6}
          style={{ ...inputStyle, letterSpacing: recovery ? "0.1em" : "0.4em" }}
        />
        <label htmlFor="mfaCode" style={{ color: "#64748b" }}>
          {recovery ? t("mfa.recoveryLabel") : t("mfa.codeLabel")}
        </label>
      </div>
      <ErrorAlert message={error} />
      <SubmitButton busy={busy} label={submitLabel ?? t("mfa.verify")} />
      {allowRecovery && (
        <button
          type="button"
          className="btn btn-link w-100 mt-2 small text-decoration-none"
          onClick={() => {
            setRecovery(!recovery);
            setCode("");
          }}
        >
          {recovery ? t("mfa.useApp") : t("mfa.useRecovery")}
        </button>
      )}
    </form>
  );
}

/** QR code drawn in the browser: the secret is never sent to an outside QR service. */
function QrImage({ text }: { text: string }) {
  const { t } = useI18n();
  const src = useMemo(() => {
    const qr = qrcode(0, "M");
    qr.addData(text);
    qr.make();
    return qr.createDataURL(5, 4);
  }, [text]);
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt={t("QR code for your authenticator app")} width={200} height={200} />;
}

/** Enrolment: show the QR + manual key, then confirm with a code. */
export function MfaEnrolForm({
  secret,
  otpauthUri,
  onConfirm,
  error,
  busy,
}: {
  secret: string;
  otpauthUri: string;
  onConfirm: (code: string) => void;
  error: string;
  busy: boolean;
}) {
  const { t } = useI18n();
  const grouped = secret.replace(/(.{4})/g, "$1 ").trim();
  return (
    <div>
      <p className="small mb-2" style={{ color: "#475569" }}>
        <strong>1.</strong> {t("mfa.setupStep1")}
      </p>
      <div className="text-center mb-2">
        <QrImage text={otpauthUri} />
      </div>
      <p className="small mb-1" style={{ color: "#64748b" }}>
        {t("mfa.setupManual")}
      </p>
      <p className="font-monospace small text-center p-2 rounded-3 mb-3 user-select-all" style={{ background: "#f1f5f9" }}>
        {grouped}
      </p>
      <p className="small mb-2" style={{ color: "#475569" }}>
        <strong>2.</strong> {t("mfa.setupStep2")}
      </p>
      <MfaCodeForm
        onSubmit={onConfirm}
        error={error}
        busy={busy}
        allowRecovery={false}
        submitLabel={t("mfa.enable")}
      />
    </div>
  );
}

/** One-time display of recovery codes. */
export function RecoveryCodes({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  const { t } = useI18n();
  const [copied, setCopied] = useState(false);
  const text = codes.join("\n");

  function download() {
    const blob = new Blob([`${t("SPIMIS recovery codes")}\n\n${text}\n`], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "spimis-recovery-codes.txt";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div>
      <h3 className="h5 fw-bold mb-2" style={{ color: "#0f172a" }}>
        {t("mfa.codesTitle")}
      </h3>
      <p className="small" style={{ color: "#64748b" }}>
        {t("mfa.codesHelp")}
      </p>
      <div className="row row-cols-2 g-2 font-monospace mb-3 p-3 rounded-3" style={{ background: "#f1f5f9" }}>
        {codes.map((c) => (
          <div key={c} className="col text-center">
            {c}
          </div>
        ))}
      </div>
      <div className="d-flex gap-2 mb-3">
        <button
          type="button"
          className="btn btn-outline-secondary flex-fill"
          onClick={async () => {
            await navigator.clipboard.writeText(text);
            setCopied(true);
          }}
        >
          <i className={`bi ${copied ? "bi-check2" : "bi-clipboard"} me-1`} />
          {copied ? t("mfa.codesCopied") : t("mfa.codesCopy")}
        </button>
        <button type="button" className="btn btn-outline-secondary flex-fill" onClick={download}>
          <i className="bi bi-download me-1" />
          {t("mfa.codesDownload")}
        </button>
      </div>
      <button
        type="button"
        className="btn btn-lg w-100 py-3 fw-semibold border-0 rounded-3"
        style={primaryBtn}
        onClick={onDone}
      >
        {t("mfa.codesDone")}
      </button>
    </div>
  );
}
