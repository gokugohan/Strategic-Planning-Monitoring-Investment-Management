"use client";

/* What the public figures are, how their status is decided, and how the site works. */

import { useEffect, useState } from "react";

import { OpenDataLinks } from "@/components/public/PublicShell";
import styles from "@/components/public/public.module.css";
import { usePublicText } from "@/lib/publicText";
import { useSettings } from "@/lib/settings";

export default function PublicAboutPage() {
  const t = usePublicText();
  const { settings } = useSettings();
  const [ready, setReady] = useState(false);
  // The page is drawn after the browser looked for the part named in the address.
  useEffect(() => {
    if (!ready) setReady(true);
    else if (window.location.hash) document.getElementById(window.location.hash.slice(1))?.scrollIntoView();
  }, [ready]);

  const parts: [id: string, title: string, text: string][] = [
    ["about", t("aboutSite"), t("aboutSiteText")],
    ["sources", t("sources"), t("sourcesText")],
    ["status", t("methodTitle"), `${t("method")} ${t("checked")}`],
    ["people", t("protect"), t("hiddenNote").replace("{n}", String(settings.small_group_threshold))],
    ["privacy", t("privacy"), t("privacyText")],
    ["accessibility", t("accessibility"), t("accessibilityText")],
  ];
  return (
    <div className="container-xl py-4">
      <div className={styles.text}>
        <h1 className="h3 fw-bold mb-4">{t("about")}</h1>
        {parts.map(([id, title, text]) => (
          <section key={id} id={id}>
            <h2>{title}</h2>
            <p className="mb-0">{text}</p>
          </section>
        ))}
        <section id="data">
          <h2>{t("openData")}</h2>
          <p className="mb-2">{t("openDataText")}</p>
          <OpenDataLinks />
        </section>
        {settings.support_email && (
          <section id="contact">
            <h2>{t("contact")}</h2>
            <a href={`mailto:${settings.support_email}`}>{settings.support_email}</a>
          </section>
        )}
      </div>
    </div>
  );
}
