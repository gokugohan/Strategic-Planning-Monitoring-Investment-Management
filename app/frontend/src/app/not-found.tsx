"use client";

import Link from "next/link";

import { useI18n } from "@/lib/i18n";

export default function NotFound() {
  const { t } = useI18n();
  return (
    <main className="container py-5 text-center">
      <h1 className="h3">{t("notFound.title")}</h1>
      <p className="text-secondary">{t("notFound.text")}</p>
      <Link href="/overview" className="btn btn-primary">{t("shell.home")}</Link>
    </main>
  );
}
