"use client";

import Link from "next/link";
import { useEffect } from "react";

import { useI18n } from "@/lib/i18n";

/** Shown instead of a page that failed while drawing. */
export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  const { t } = useI18n();
  useEffect(() => console.error(error), [error]);
  return (
    <main className="container py-5 text-center">
      <h1 className="h3">{t("errorPage.title")}</h1>
      <p className="text-secondary">{t("errorPage.text")}</p>
      <button type="button" className="btn btn-primary me-2" onClick={reset}>{t("c.tryAgain")}</button>
      <Link href="/overview" className="btn btn-outline-secondary">{t("shell.home")}</Link>
      {error.digest && <p className="small text-secondary mt-3">{error.digest}</p>}
    </main>
  );
}
