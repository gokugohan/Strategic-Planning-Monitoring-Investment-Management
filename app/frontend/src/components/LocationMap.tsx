"use client";

import "leaflet/dist/leaflet.css";
import type * as Leaflet from "leaflet";
import { useEffect, useRef, useState } from "react";

import { openMap, TL_MUNICIPALITIES } from "@/lib/baseMap";
import { useI18n } from "@/lib/i18n";

/** One place on a map. With ``onPick`` a click chooses it. */
export function LocationMap({
  latitude,
  longitude,
  municipality,
  onPick,
  height = 280,
}: {
  latitude: number | null;
  longitude: number | null;
  /** Shown while no place is chosen. */
  municipality?: string | null;
  onPick?: (latitude: number, longitude: number) => void;
  height?: number;
}) {
  const { t } = useI18n();
  const box = useRef<HTMLDivElement>(null);
  const pick = useRef(onPick);
  pick.current = onPick;
  const [ready, setReady] = useState<{ L: typeof Leaflet; map: Leaflet.Map } | null>(null);

  useEffect(() => {
    let gone = false;
    let made: Leaflet.Map | null = null;
    (async () => {
      const L = await import("leaflet");
      if (gone || !box.current) return;
      const map = await openMap(L, box.current, () => gone, (m) => (made = m));
      if (!map) return;
      map.on("click", (e) => {
        const at = e.latlng.wrap();
        if (!pick.current) return;
        pick.current(at.lat, at.lng);
        // For the form it is an entry like any other.
        box.current?.dispatchEvent(new Event("input", { bubbles: true }));
      });
      setReady({ L, map });
    })();
    return () => {
      gone = true;
      made?.remove();
      setReady(null);
    };
  }, []);

  useEffect(() => {
    if (!ready || latitude === null || longitude === null) return;
    const mark = ready.L.circleMarker([latitude, longitude], {
      radius: 10,
      color: "#fff",
      weight: 3,
      fillColor: "#ce1126",
      fillOpacity: 1,
      interactive: false,
    }).addTo(ready.map);
    ready.map.setView([latitude, longitude], Math.max(ready.map.getZoom(), 13));
    return () => {
      mark.remove();
    };
  }, [ready, latitude, longitude]);

  useEffect(() => {
    if (!ready || latitude !== null) return;
    const middle = TL_MUNICIPALITIES.find((m) => m.name === municipality);
    if (middle) ready.map.setView([middle.lat, middle.lng], 11);
  }, [ready, latitude, municipality]);

  return (
    <div
      ref={box}
      role="region"
      aria-label={t("Map of the location")}
      className="rounded-3 border"
      style={{ height, width: "100%", cursor: onPick ? "crosshair" : undefined, zIndex: 0 }}
    />
  );
}
