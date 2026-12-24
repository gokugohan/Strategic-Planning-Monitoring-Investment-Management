"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { apiFetch, type Paginated } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

/** Tells the bell in the top bar to count again. */
const changed = () => window.dispatchEvent(new Event("spimis:notifications"));

interface NotificationRow {
  id: number;
  title: string;
  message: string;
  level: string;
  category: string;
  url: string;
  is_read: boolean;
  created_at: string;
}

const LEVEL_BORDER: Record<string, string> = {
  info: "border-info",
  success: "border-success",
  warning: "border-warning",
  error: "border-danger",
};

export default function NotificationsPage() {
  const { t, locale } = useI18n();
  const [items, setItems] = useState<NotificationRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  const load = useCallback(async () => {
    const data = await apiFetch<Paginated<NotificationRow>>(`/api/notifications/?lang=${locale}&page_size=200`);
    setItems(data.results);
  }, [locale]);

  useEffect(() => {
    setFailed(false);
    load()
      .catch(() => setFailed(true))
      .finally(() => setLoading(false));
  }, [load]);

  async function markRead(id: number) {
    await apiFetch(`/api/notifications/${id}/mark_read/`, { method: "POST" });
    changed();
    await load();
  }

  async function markAllRead() {
    await apiFetch("/api/notifications/mark_all_read/", { method: "POST" });
    changed();
    await load();
  }

  return (
    <div>
      <div className="d-flex flex-wrap gap-2 align-items-center justify-content-between mb-4">
        <h1 className="h3 fw-semibold mb-0">{t("notifications.title")}</h1>
        <button className="btn btn-outline-secondary" onClick={markAllRead}>
          {t("notifications.markAllRead")}
        </button>
      </div>

      {loading ? (
        <p className="text-secondary small">{t("common.loading")}</p>
      ) : failed ? (
        <LoadFailed text={t("notifications.failed")} />
      ) : items.length === 0 ? (
        <p className="text-secondary small">{t("notifications.empty")}</p>
      ) : (
        <div className="d-flex flex-column gap-2">
          {items.map((n) => (
            <div
              key={n.id}
              className={`card border-start border-4 ${LEVEL_BORDER[n.level] || "border-secondary"} ${
                n.is_read ? "opacity-75" : ""
              }`}
            >
              <div className="card-body py-2 d-flex justify-content-between align-items-start">
                <div>
                  <p className="fw-medium mb-1">
                    {n.title}
                    {!n.is_read && <span className="badge bg-primary ms-2">{t("notifications.new")}</span>}
                  </p>
                  {n.message && (
                    <p className="text-secondary small mb-1 text-break" style={{ whiteSpace: "pre-line" }}>
                      {n.message}
                    </p>
                  )}
                  <p className="text-secondary small mb-0">
                    {new Date(n.created_at).toLocaleString("en-GB", {
                      dateStyle: "short",
                      timeStyle: "short",
                    })}
                  </p>
                  {n.url.startsWith("/") && (
                    <Link
                      href={n.url}
                      className="btn btn-sm btn-outline-primary mt-2 touch-target"
                      aria-label={`${t("notifications.open")}: ${n.title}`}
                      onClick={() => {
                        if (!n.is_read) markRead(n.id).catch(() => {});
                      }}
                    >
                      {t("notifications.open")}
                    </Link>
                  )}
                </div>
                {!n.is_read && (
                  <button
                    className="btn btn-sm btn-link text-decoration-none touch-target"
                    onClick={() => markRead(n.id)}
                    title={t("notifications.markRead")}
                    aria-label={t("notifications.markRead")}
                  >
                    ✓
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
