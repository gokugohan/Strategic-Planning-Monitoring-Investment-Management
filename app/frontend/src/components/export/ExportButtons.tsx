"use client";

import { type RefObject, useState } from "react";

import type { ExportFormat } from "@/lib/exportImage";

interface Props {
  /** The part of the page to download. */
  target: RefObject<HTMLElement | null>;
  /** Used as the PDF heading and in the file name. */
  title: string;
  formats?: ExportFormat[];
  size?: "sm" | "md";
  label?: string;
}

const LABEL: Record<ExportFormat, string> = { pdf: "PDF", jpg: "JPG", png: "PNG" };

/** Download buttons for a dashboard or chart; hidden from the download itself. */
export default function ExportButtons({ target, title, formats = ["pdf", "jpg"], size = "sm", label = "Download" }: Props) {
  const [busy, setBusy] = useState<ExportFormat | null>(null);
  const [error, setError] = useState("");

  async function run(format: ExportFormat) {
    if (!target.current || busy) return;
    setBusy(format);
    setError("");
    try {
      const { exportNode } = await import("@/lib/exportImage");
      await exportNode(target.current, title, format);
    } catch {
      setError("The download could not be made. Try again, or use your browser's print.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div data-export-ignore className="d-inline-flex flex-column align-items-end">
      <div className="btn-group" role="group" aria-label={`${label} ${title}`}>
        <span className={`btn btn-outline-secondary disabled border-end-0 ${size === "sm" ? "btn-sm" : ""}`} aria-hidden="true">
          <i className="bi bi-download me-1" />
          {label}
        </span>
        {formats.map((f) => (
          <button
            key={f}
            type="button"
            className={`btn btn-outline-secondary ${size === "sm" ? "btn-sm" : ""}`}
            onClick={() => run(f)}
            disabled={busy !== null}
            aria-label={`${label} as ${LABEL[f]}`}
          >
            {busy === f ? <span className="spinner-border spinner-border-sm" role="status" aria-label="Preparing" /> : LABEL[f]}
          </button>
        ))}
      </div>
      {error && (
        <div className="small text-danger mt-1" role="alert">
          {error}
        </div>
      )}
    </div>
  );
}
