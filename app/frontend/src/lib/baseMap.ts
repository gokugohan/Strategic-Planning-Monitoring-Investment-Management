import type * as Leaflet from "leaflet";

import { googleHybridLayer } from "./googleTiles";

// Approximate middle of each municipality.
export const TL_MUNICIPALITIES = [
  { name: "Dili", lat: -8.559, lng: 125.579 },
  { name: "Ataúro", lat: -8.24, lng: 125.58 },
  { name: "Baucau", lat: -8.468, lng: 126.458 },
  { name: "Ermera", lat: -8.751, lng: 125.398 },
  { name: "Liquiçá", lat: -8.597, lng: 125.347 },
  { name: "Aileu", lat: -8.729, lng: 125.569 },
  { name: "Ainaro", lat: -9.009, lng: 125.512 },
  { name: "Manufahi", lat: -8.99, lng: 125.66 },
  { name: "Manatuto", lat: -8.515, lng: 126.015 },
  { name: "Viqueque", lat: -8.858, lng: 126.362 },
  { name: "Lautém", lat: -8.364, lng: 126.904 },
  { name: "Los Palos", lat: -8.512, lng: 126.988 },
  { name: "Bobonaro", lat: -8.966, lng: 125.232 },
  { name: "Cova Lima", lat: -9.283, lng: 125.258 },
  { name: "Oecusse", lat: -9.196, lng: 124.378 },
];

/** A map of Timor-Leste in ``element``, with the choice of base maps.
 * Resolves to null when ``cancelled`` says that the page has gone meanwhile. */
export async function openMap(
  L: typeof Leaflet,
  element: HTMLElement,
  cancelled: () => boolean,
  keep: (map: Leaflet.Map) => void,
): Promise<Leaflet.Map | null> {
  // Google Hybrid (satellite with roads and names) by default. With an API
  // key the licensed Map Tiles API is used; without one, Google's public
  // tile server.
  const map = L.map(element, { zoomControl: true, maxZoom: 20 }).setView([-8.87, 125.7], 9);
  keep(map);
  const googleTiles = (layers: string) =>
    L.tileLayer(`https://{s}.google.com/vt/lyrs=${layers}&x={x}&y={y}&z={z}`, {
      maxZoom: 20,
      subdomains: ["mt0", "mt1", "mt2", "mt3"],
      attribution: '&copy; <a href="https://www.google.tl/maps" target="_blank" rel="noopener noreferrer">Google</a>',
    });
  const streets = L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>',
    subdomains: "abcd",
    maxZoom: 19,
  });
  const googleHybrid = (await googleHybridLayer(L, map)) ?? googleTiles("s,h");
  if (cancelled()) return null; // the page has already removed the map
  googleHybrid.addTo(map);
  L.control
    .layers(
      { "Google Hybrid": googleHybrid, "Google Streets": googleTiles("m"), "Light map": streets },
      undefined,
      { position: "topright" },
    )
    .addTo(map);
  return map;
}
