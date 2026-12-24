"use client";

import { useState, type FormEvent } from "react";

import { LocationField, NO_PLACE, type Place } from "@/components/LocationField";
import { LocationMap } from "@/components/LocationMap";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { errorText } from "@/lib/programmes";
import type { Project } from "@/lib/projects";

/** Where the project is. A project approved without a location gets it here, once. */
export function LocationCard({
  project,
  canEdit,
  onSaved,
}: {
  project: Project;
  canEdit: boolean;
  onSaved: (message: string) => Promise<void>;
}) {
  const { t } = useI18n();
  const [editing, setEditing] = useState(false);
  const [place, setPlace] = useState<Place>(NO_PLACE);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const known = project.latitude !== null && project.longitude !== null;

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiFetch(`/api/projects/${project.id}/`, { method: "PATCH", body: JSON.stringify(place) });
      setEditing(false);
      await onSaved(t("The location is saved."));
    } catch (err) {
      setError(errorText(err, t("c.saveFailed")));
    } finally {
      setBusy(false);
    }
  }

  if (!known && !canEdit) return null;
  return (
    <div className="card mb-3">
      <div className="card-body">
        <h2 className="h6">{t("Location")}</h2>
        {known ? (
          <LocationMap latitude={Number(project.latitude)} longitude={Number(project.longitude)} />
        ) : !editing ? (
          <div className="d-flex flex-wrap gap-2 align-items-center justify-content-between">
            <span className="small text-secondary">
              {t("This project has no location, so it is not on the project map.")}
            </span>
            <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setEditing(true)}>
              <i className="bi bi-geo-alt me-1" aria-hidden />
              {t("Add the location")}
            </button>
          </div>
        ) : (
          <form onSubmit={save}>
            <p className="small text-secondary mb-2">{t("Check the place well: it cannot be changed afterwards.")}</p>
            <LocationField id="project-place" place={place} municipality={project.municipality_name} onChange={setPlace} />
            {error && <div className="alert alert-danger py-2 small mt-2 mb-0" role="alert">{error}</div>}
            <div className="d-flex gap-2 mt-3">
              <button className="btn btn-sm btn-primary" disabled={busy || !place.latitude || !place.longitude}>
                {t("c.save")}
              </button>
              <button
                type="button"
                className="btn btn-sm btn-outline-secondary"
                onClick={() => {
                  setEditing(false);
                  setPlace(NO_PLACE);
                  setError("");
                }}
              >
                {t("c.cancel")}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
