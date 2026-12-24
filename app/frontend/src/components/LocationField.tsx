"use client";

import { LocationMap } from "@/components/LocationMap";
import { useI18n } from "@/lib/i18n";

export interface Place {
  latitude: string;
  longitude: string;
}

export const NO_PLACE: Place = { latitude: "", longitude: "" };

/** A coordinate as a number, or null when it is empty or impossible. */
const coordinate = (text: string, limit: number) => {
  const n = Number(text);
  return text.trim() && Number.isFinite(n) && Math.abs(n) <= limit ? n : null;
};

/** Where a project is: a click on the map, or the two coordinates typed. */
export function LocationField({
  id,
  place,
  municipality,
  onChange,
}: {
  id: string;
  place: Place;
  municipality?: string | null;
  onChange: (place: Place) => void;
}) {
  const { t } = useI18n();
  const latitude = coordinate(place.latitude, 90);
  const longitude = coordinate(place.longitude, 180);
  const both = latitude !== null && longitude !== null;
  const input = (key: keyof Place, label: string, limit: number) => (
    <div className="col-6 col-md-4">
      <label className="form-label small" htmlFor={`${id}-${key}`}>{label}</label>
      <input
        id={`${id}-${key}`}
        type="number"
        step="0.000001"
        min={-limit}
        max={limit}
        required={Boolean(place.latitude || place.longitude)}
        className="form-control form-control-sm"
        value={place[key]}
        onChange={(e) => onChange({ ...place, [key]: e.target.value })}
      />
    </div>
  );
  return (
    <fieldset>
      <legend className="form-label fs-6 mb-1">{t("Location (optional)")}</legend>
      <p className="form-text mt-0 mb-2">
        {t("Click the place on the map, or type the coordinates. It then appears on the project map.")}
      </p>
      <LocationMap
        latitude={both ? latitude : null}
        longitude={both ? longitude : null}
        municipality={municipality}
        onPick={(lat, lng) => onChange({ latitude: lat.toFixed(6), longitude: lng.toFixed(6) })}
      />
      <div className="row g-2 mt-1 align-items-end">
        {input("latitude", t("Latitude"), 90)}
        {input("longitude", t("Longitude"), 180)}
        {(place.latitude || place.longitude) && (
          <div className="col-auto">
            <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => onChange(NO_PLACE)}>
              {t("Remove the location")}
            </button>
          </div>
        )}
      </div>
    </fieldset>
  );
}
