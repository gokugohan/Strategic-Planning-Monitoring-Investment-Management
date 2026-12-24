"use client";

import { useCallback, useEffect, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { Confirm } from "@/components/Modal";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";

interface Item {
  id: number;
  entity_type: string;
  entity_model: string;
  display_name: string;
  deleted_at: string | null;
  deleted_by: string;
  deleted_by_email: string;
}
type Action = "restore" | "hard-delete";

export default function RecycleBinPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [items, setItems] = useState<Item[] | null>(null);
  const [types, setTypes] = useState<string[]>([]);
  const [type, setType] = useState("");
  const [failed, setFailed] = useState(false);
  const [asking, setAsking] = useState<{ item: Item; action: Action } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setFailed(false);
    try {
      const data = await apiFetch<{ types: string[]; results: Item[] }>(
        `/api/recycle-bin/?entity=${encodeURIComponent(type)}`,
      );
      setItems(data.results);
      setTypes(data.types);
    } catch {
      setFailed(true);
    }
  }, [type]);

  useEffect(() => {
    load();
  }, [load]);

  async function confirm() {
    if (!asking) return;
    setBusy(true);
    setError("");
    try {
      await apiFetch(`/api/recycle-bin/${asking.action}/`, {
        method: "POST",
        body: JSON.stringify({ entity_model: asking.item.entity_model, id: asking.item.id }),
      });
      setAsking(null);
      await load();
    } catch (e) {
      setError(errorText(e, t("c.failed")));
    } finally {
      setBusy(false);
    }
  }

  const ask = (item: Item, action: Action) => {
    setError("");
    setAsking({ item, action });
  };
  const forGood = asking?.action === "hard-delete";

  return (
    <div>
      <h1 className="h3 mb-1">{t("Recycle bin")}</h1>
      <p className="text-secondary">{t("Deleted records stay here until they are restored or deleted for good.")}</p>

      <div className="mb-3" style={{ maxWidth: 320 }}>
        <label className="form-label" htmlFor="bin-type">{t("Kind of record")}</label>
        <select id="bin-type" className="form-select" value={type} onChange={(e) => setType(e.target.value)}>
          <option value="">{t("c.all")}</option>
          {types.map((name) => <option key={name} value={name}>{t(name)}</option>)}
        </select>
      </div>

      {failed && <LoadFailed onRetry={load} />}
      <div className="card">
        {!items && !failed && <div className="card-body text-secondary">{t("c.loading")}</div>}
        {items?.length === 0 && <div className="card-body text-secondary">{t("The recycle bin is empty.")}</div>}
        {!!items?.length && (
          <div className="table-responsive" tabIndex={0} role="region" aria-label={t("Recycle bin")}>
            <table className="table align-middle mb-0">
              <thead>
                <tr>
                  <th>{t("Kind of record")}</th>
                  <th>{t("c.name")}</th>
                  <th>{t("Deleted")}</th>
                  <th>{t("Deleted by")}</th>
                  <th className="text-end">{t("c.actions")}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={`${item.entity_model}-${item.id}`}>
                    <td>{t(item.entity_type)}</td>
                    <td className="fw-medium">{item.display_name}</td>
                    <td className="text-nowrap">
                      {item.deleted_at
                        ? new Date(item.deleted_at).toLocaleString("en-GB", { dateStyle: "short", timeStyle: "short" })
                        : "—"}
                    </td>
                    <td>
                      <div>{item.deleted_by || "—"}</div>
                      <div className="small text-secondary">{item.deleted_by_email}</div>
                    </td>
                    <td className="text-end text-nowrap">
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-secondary"
                        onClick={() => ask(item, "restore")}
                      >
                        {t("Restore")}
                      </button>
                      {user?.is_superuser && (
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-danger ms-1"
                          onClick={() => ask(item, "hard-delete")}
                        >
                          {t("Delete for good")}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {asking && (
        <Confirm
          title={t(forGood ? "Delete “{name}” for good?" : "Restore “{name}”?", { name: asking.item.display_name })}
          action={t(forGood ? "Delete for good" : "Restore")}
          danger={forGood}
          busy={busy}
          error={error}
          onConfirm={confirm}
          onClose={() => setAsking(null)}
        >
          {forGood && <p className="mb-0">{t("This cannot be undone.")}</p>}
        </Confirm>
      )}
    </div>
  );
}
