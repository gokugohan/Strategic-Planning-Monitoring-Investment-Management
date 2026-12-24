"use client";

import { usePublicText } from "@/lib/publicText";

import styles from "./public.module.css";

/** Says at the top of the public pages and the sign-in page that this is not a
 * portal of the government. Remove it only when the ministry takes the system over. */
export function UnofficialNotice() {
  const t = usePublicText();
  return (
    <div role="note" className={styles.notice}>
      <div className="container-xl d-flex gap-2 py-2">
        <i className="bi bi-info-circle" aria-hidden="true" />
        <p className="mb-0"><strong>{t("noticeTitle")}</strong> {t("noticeText")}</p>
      </div>
    </div>
  );
}
