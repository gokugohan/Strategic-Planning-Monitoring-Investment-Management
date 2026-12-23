"use client";

import { useEffect, useState, type FormEvent } from "react";

import { apiUpload } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";
import { useSettings } from "@/lib/settings";

type Image = "logo" | "favicon";

const TEXTS = [
  { name: "portal_short_name", label: "Short name", help: "In the menu, the footer and e-mails.", required: true },
  { name: "portal_name", label: "Full name", help: "On the sign-in page and on reports.", required: true },
  { name: "portal_tagline", label: "Tagline", help: "Under the name on the sign-in page.", required: true },
  { name: "institution", label: "Institution", help: "The ministry that runs the system.", required: false },
  { name: "support_email", label: "Support e-mail", help: "Where people can ask for help.", required: false },
] as const;

export default function PortalSettingsPage() {
  const { t } = useI18n();
  const { settings, reloadSettings } = useSettings();
  const [form, setForm] = useState(settings);
  // A file is a new image, null removes it, undefined keeps the current one.
  const [images, setImages] = useState<Partial<Record<Image, File | null>>>({});
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setForm(settings);
    setImages({});
  }, [settings]);

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setSaved(false);
    try {
      const body = new FormData();
      for (const { name } of TEXTS) body.append(name, form[name] ?? "");
      body.append("maintenance_mode", form.maintenance_mode ? "True" : "False");
      body.append("review_indicator_data", form.review_indicator_data ? "True" : "False");
      body.append("small_group_threshold", String(form.small_group_threshold));
      for (const [name, file] of Object.entries(images)) {
        if (file !== undefined) body.append(name, file ?? "");
      }
      await apiUpload("/api/portal/settings/", body, "PATCH");
      await reloadSettings();
      setSaved(true);
    } catch (e) {
      setError(errorText(e, t("c.saveFailed")));
    } finally {
      setBusy(false);
    }
  }

  function imageField(name: Image, label: string, help: string) {
    const chosen = images[name];
    const current = chosen === null ? null : settings[name];
    return (
      <div className="mb-3">
        <label className="form-label" htmlFor={name}>{label}</label>
        <div className="d-flex flex-wrap align-items-center gap-3">
          {!chosen && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={current || "/logo.png"} alt="" width={48} height={48} style={{ objectFit: "contain" }} />
          )}
          <input
            id={name}
            key={chosen === null ? "removed" : "file"}
            type="file"
            className="form-control w-auto"
            accept="image/png,image/jpeg,image/webp,image/x-icon"
            aria-describedby={`${name}-help`}
            onChange={(e) => setImages({ ...images, [name]: e.target.files?.[0] })}
          />
          {(chosen || current) && (
            <button
              type="button"
              className="btn btn-outline-secondary"
              onClick={() => setImages({ ...images, [name]: null })}
            >
              {t("Use the standard image")}
            </button>
          )}
        </div>
        <div id={`${name}-help`} className="form-text">{help}</div>
      </div>
    );
  }

  return (
    <div>
      <h1 className="h3 mb-1">{t("System settings")}</h1>
      <p className="text-secondary">{t("The name and image of the system, and maintenance.")}</p>
      <form className="card" style={{ maxWidth: 760 }} onSubmit={save}>
        <div className="card-body">
          {TEXTS.map((f) => (
            <div key={f.name} className="mb-3">
              <label className="form-label" htmlFor={f.name}>
                {t(f.label)}
                {f.required && <span className="text-danger" aria-hidden> *</span>}
              </label>
              <input
                id={f.name}
                type={f.name === "support_email" ? "email" : "text"}
                className="form-control"
                required={f.required}
                aria-describedby={`${f.name}-help`}
                value={form[f.name] ?? ""}
                onChange={(e) => setForm({ ...form, [f.name]: e.target.value })}
              />
              <div id={`${f.name}-help`} className="form-text">{t(f.help)}</div>
            </div>
          ))}
          {imageField("logo", t("Logo"), t("A square PNG, JPG or WebP image."))}
          {imageField("favicon", t("Browser icon"), t("32 × 32 or 64 × 64 pixels. Without one, the logo is used."))}
          <div className="form-check form-switch mb-3">
            <input
              id="review"
              type="checkbox"
              role="switch"
              className="form-check-input"
              aria-describedby="review-help"
              checked={form.review_indicator_data}
              onChange={(e) => setForm({ ...form, review_indicator_data: e.target.checked })}
            />
            <label className="form-check-label" htmlFor="review">{t("Review indicator values")}</label>
            <div id="review-help" className="form-text">{t("New and corrected values count only after a second person has approved them.")}</div>
          </div>
          <div className="mb-3">
            <label className="form-label" htmlFor="small-groups">{t("Smallest group in public data")}</label>
            <input
              id="small-groups"
              type="number"
              className="form-control"
              style={{ maxWidth: 120 }}
              min={3}
              max={100}
              required
              aria-describedby="small-groups-help"
              value={form.small_group_threshold || ""}
              onChange={(e) => setForm({ ...form, small_group_threshold: Number(e.target.value) })}
            />
            <div id="small-groups-help" className="form-text">
              {t("Public pages and open data hide numbers of people below this, and as many other groups as needed so that the hidden number cannot be calculated.")}
            </div>
          </div>
          <div className="form-check form-switch">
            <input
              id="maintenance"
              type="checkbox"
              role="switch"
              className="form-check-input"
              aria-describedby="maintenance-help"
              checked={form.maintenance_mode}
              onChange={(e) => setForm({ ...form, maintenance_mode: e.target.checked })}
            />
            <label className="form-check-label" htmlFor="maintenance">{t("Maintenance mode")}</label>
            <div id="maintenance-help" className="form-text">{t("Only administrators can use the system while this is on.")}</div>
          </div>
        </div>
        <div className="card-footer">
          {error && <div className="alert alert-danger py-2" role="alert">{error}</div>}
          {saved && <div className="alert alert-success py-2" role="status">{t("c.saved")}</div>}
          <button type="submit" className="btn btn-primary" disabled={busy}>{t(busy ? "c.saving" : "c.save")}</button>
        </div>
      </form>
    </div>
  );
}
