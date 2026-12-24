"use client";

import "leaflet/dist/leaflet.css";
import { useCallback, useEffect, useRef, useState } from "react";

import { LoadFailed } from "@/components/LoadFailed";
import { apiFetch, type Paginated } from "@/lib/api";
import { openMap, TL_MUNICIPALITIES } from "@/lib/baseMap";
import { useI18n } from "@/lib/i18n";
import { recordPath } from "@/lib/recordPath";

interface GeoFeature {
  geometry: { coordinates: [number, number] };
  properties: { id: number; code: string; title: string; ministry: string; municipality_id: number | null; status: string | null };
}

interface FeatureCollection {
  features: GeoFeature[];
}

interface Municipality {
  id: number;
  name: string;
}

interface Ministry {
  id: number;
  name: string;
}

const escapeHtml = (unsafe: string | null | undefined) => {
  if (!unsafe) return "";
  return String(unsafe)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
};

export default function MapPage() {
  const { t } = useI18n();
  const mapRef = useRef<HTMLDivElement>(null);
  const mapInstanceRef = useRef<import("leaflet").Map | null>(null);
  const [count, setCount] = useState<number | null>(null);
  const [municipalities, setMunicipalities] = useState<Municipality[]>([]);
  const [ministries, setMinistries] = useState<Ministry[]>([]);
  const [filterMunicipality, setFilterMunicipality] = useState<string>("");
  const [filterMinistry, setFilterMinistry] = useState<string>("");
  const [allFeatures, setAllFeatures] = useState<GeoFeature[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const markerGroupRef = useRef<import("leaflet").FeatureGroup | null>(null);
  const [mapReady, setMapReady] = useState(false);

  const loadProjects = useCallback(() => {
    setFailed(false);
    apiFetch<FeatureCollection>("/api/project-proposals/geojson/")
      .then((fc) => setAllFeatures(fc.features))
      .catch(() => setFailed(true));
  }, []);
  useEffect(loadProjects, [loadProjects]);

  // Load filter reference data
  useEffect(() => {
    apiFetch<Paginated<Municipality>>("/api/municipalities/?page_size=100")
      .then((d) => setMunicipalities(d.results))
      .catch(() => {});
    apiFetch<Paginated<Ministry>>("/api/ministries/?page_size=100")
      .then((d) => setMinistries(d.results))
      .catch(() => {});
  }, []);

  // Initialize map once
  useEffect(() => {
    let cancelled = false;

    (async () => {
      const L = await import("leaflet");
      if (cancelled || !mapRef.current || mapInstanceRef.current) return;

      const map = await openMap(L, mapRef.current, () => cancelled, (m) => (mapInstanceRef.current = m));
      if (!map) return;

      // Add municipality name labels as lightweight markers
      TL_MUNICIPALITIES.forEach((m) => {
        L.marker([m.lat, m.lng], {
          icon: L.divIcon({
            className: "",
            html: `<span style="font-size:11px;color:#374151;font-weight:600;background:rgba(255,255,255,0.7);padding:2px 6px;border-radius:4px;white-space:nowrap;">${m.name}</span>`,
            iconAnchor: [30, 10],
          }),
        }).addTo(map);
      });

      markerGroupRef.current = L.featureGroup().addTo(map);
      setMapReady(true);
    })();

    return () => {
      cancelled = true;
      setMapReady(false);
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
    };
  }, []);

  // Re-render markers whenever filter or data changes
  const updateMarkers = useCallback(async () => {
    const L = await import("leaflet");
    const map = mapInstanceRef.current;
    const group = markerGroupRef.current;
    if (!map || !group || !allFeatures) return;

    group.clearLayers();

    const filtered = allFeatures.filter((f) => {
      const matchMunicipality =
        !filterMunicipality ||
        f.properties.municipality_id === Number(filterMunicipality);
      const matchMinistry =
        !filterMinistry || f.properties.ministry === filterMinistry;
      return matchMunicipality && matchMinistry;
    });

    for (const f of filtered) {
      const [lng, lat] = f.geometry.coordinates;
      const isApproved = f.properties.status?.toLowerCase().includes("approv");
      const markerColor = isApproved ? "#10b981" : "#ce1126";

      L.circleMarker([lat, lng], {
        radius: 9,
        color: "#fff",
        weight: 2,
        fillColor: markerColor,
        fillOpacity: 0.9,
      })
        .bindPopup(
          `<div style="min-width:180px">
            <div style="font-weight:700;font-size:13px;margin-bottom:4px">${escapeHtml(f.properties.code)}</div>
            <div style="font-size:12px;margin-bottom:6px">${escapeHtml(f.properties.title)}</div>
            <div style="font-size:11px;color:#6b7280">${escapeHtml(f.properties.ministry)}</div>
            <div style="margin-top:6px">
              <span style="font-size:11px;padding:2px 8px;border-radius:12px;background:${markerColor};color:#fff">${escapeHtml(f.properties.status ?? "—")}</span>
            </div>
            <a href="${recordPath("/appraisal/proposals", f.properties.id, f.properties.title)}" style="display:inline-block;margin-top:8px;font-size:12px">${escapeHtml(t("Open the proposal"))}</a>
          </div>`
        )
        .addTo(group);
    }

    setCount(filtered.length);
  }, [allFeatures, filterMunicipality, filterMinistry, t]);

  useEffect(() => {
    if (mapReady) updateMarkers();
  }, [mapReady, updateMarkers]);

  return (
    <div>
      <div className="d-flex flex-wrap gap-2 align-items-center justify-content-between mb-3">
        <h1 className="h3 fw-semibold mb-0">{t("map.title")}</h1>
        <div className="d-flex align-items-center gap-2">
          {count !== null && (
            <span className="badge bg-white text-dark border p-2">
              <i className="bi bi-geo-alt-fill text-primary me-1" />
              {t("Projects on the map: {n}", { n: count })}
            </span>
          )}
          <button
            type="button"
            className="btn btn-outline-secondary btn-sm"
            aria-label={t("Filters")}
            aria-expanded={sidebarOpen}
            onClick={() => setSidebarOpen((s) => !s)}
          >
            <i className={`bi bi-funnel${sidebarOpen ? "-fill" : ""}`} />
          </button>
        </div>
      </div>

      <div className="row g-3">
        {/* Filter Sidebar */}
        {sidebarOpen && (
          <div className="col-12 col-md-3">
            <div className="card h-100">
              <div className="card-body">
                <h2 className="h6 fw-bold text-uppercase text-secondary mb-3">
                  <i className="bi bi-funnel me-1" /> {t("Filters")}
                </h2>

                <div className="mb-3">
                  <label htmlFor="src-municipality" className="form-label small fw-medium">{t("Municipality")}</label>
                  <select id="src-municipality"
                    className="form-select form-select-sm"
                    value={filterMunicipality}
                    onChange={(e) => setFilterMunicipality(e.target.value)}
                  >
                    <option value="">{t("All Municipalities")}</option>
                    {municipalities.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="mb-3">
                  <label htmlFor="src-ministry" className="form-label small fw-medium">{t("Ministry")}</label>
                  <select id="src-ministry"
                    className="form-select form-select-sm"
                    value={filterMinistry}
                    onChange={(e) => setFilterMinistry(e.target.value)}
                  >
                    <option value="">{t("All Ministries")}</option>
                    {ministries.map((m) => (
                      <option key={m.id} value={m.name}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </div>

                <button
                  className="btn btn-outline-secondary btn-sm w-100"
                  onClick={() => {
                    setFilterMunicipality("");
                    setFilterMinistry("");
                  }}
                >
                  <i className="bi bi-arrow-counterclockwise me-1" /> {t("Reset Filters")}
                </button>

                {/* Legend */}
                <div className="mt-4">
                  <h3 className="h6 fw-bold text-uppercase text-secondary mb-2">{t("Legend")}</h3>
                  <div className="d-flex align-items-center gap-2 mb-1 small">
                    <span
                      className="rounded-circle d-inline-block"
                      style={{ width: 12, height: 12, background: "#10b981", border: "2px solid #fff", boxShadow: "0 0 0 1px #10b981" }}
                    />
                    {t("Approved Projects")}
                  </div>
                  <div className="d-flex align-items-center gap-2 small">
                    <span
                      className="rounded-circle d-inline-block"
                      style={{ width: 12, height: 12, background: "#ce1126", border: "2px solid #fff", boxShadow: "0 0 0 1px #ce1126" }}
                    />
                    {t("In Progress / Pending")}
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Map */}
        <div className={`col-12 ${sidebarOpen ? "col-md-9" : "col-md-12"}`}>
          {failed && <LoadFailed className="mb-2" onRetry={loadProjects} />}
          {count === 0 && !failed && (
            <div className="alert alert-info mb-2 small">
              <i className="bi bi-info-circle me-1" />
              {t(allFeatures?.length ? "No project matches these filters." : "map.empty")}
            </div>
          )}
          <div
            ref={mapRef}
            className="rounded-3 border"
            style={{ height: "70vh", width: "100%" }}
          />
        </div>
      </div>
    </div>
  );
}
