// Google satellite-with-labels ("hybrid") basemap through the licensed Google
// Map Tiles API. Optional: needs NEXT_PUBLIC_GOOGLE_MAPS_API_KEY; without
// it the map page uses Google's public tile server. Google's terms require the "Google Maps"
// attribution and the copyright line for the area in view, both kept up to
// date here.
import type * as Leaflet from "leaflet";

export const GOOGLE_MAPS_KEY = process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY || "";

const API = "https://tile.googleapis.com";
const SESSION_STORE = "spimis_google_tiles_session";

type Session = { session: string; expiry: number };

async function session(key: string): Promise<string> {
  // A session token is valid for about two weeks; reuse it rather than
  // creating one per page view, and renew it a day before it runs out.
  try {
    const saved = JSON.parse(localStorage.getItem(SESSION_STORE) || "null") as Session | null;
    if (saved && saved.expiry * 1000 > Date.now() + 86_400_000) return saved.session;
  } catch {
    /* ignore a damaged entry */
  }
  const resp = await fetch(`${API}/v1/createSession?key=${encodeURIComponent(key)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      mapType: "satellite",
      language: "en-US",
      region: "TL",
      layerTypes: ["layerRoadmap"],
      overlay: false,
    }),
  });
  if (!resp.ok) throw new Error(`Google Map Tiles session failed (${resp.status})`);
  const data = (await resp.json()) as { session: string; expiry: string };
  localStorage.setItem(SESSION_STORE, JSON.stringify({ session: data.session, expiry: Number(data.expiry) }));
  return data.session;
}

/** Hybrid tile layer, or null when no key is set or Google refuses the key. */
export async function googleHybridLayer(L: typeof Leaflet, map: Leaflet.Map): Promise<Leaflet.TileLayer | null> {
  if (!GOOGLE_MAPS_KEY) return null;
  let token: string;
  try {
    token = await session(GOOGLE_MAPS_KEY);
  } catch (err) {
    console.warn(err);
    localStorage.removeItem(SESSION_STORE);
    return null;
  }
  const key = encodeURIComponent(GOOGLE_MAPS_KEY);
  const layer = L.tileLayer(`${API}/v1/2dtiles/{z}/{x}/{y}?session=${token}&key=${key}`, {
    maxZoom: 20,
  });

  // Copyright for the area in view, refreshed after each move (debounced).
  let shown = "";
  const show = (text: string) => {
    if (text === shown) return;
    if (shown) map.attributionControl.removeAttribution(shown);
    map.attributionControl.addAttribution(text);
    shown = text;
  };
  let timer: ReturnType<typeof setTimeout> | undefined;
  const refresh = () => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      if (!map.hasLayer(layer)) return;
      const b = map.getBounds();
      const clamp = (v: number, lim: number) => Math.max(-lim + 0.000001, Math.min(lim - 0.000001, v));
      const q = new URLSearchParams({
        session: token,
        key: GOOGLE_MAPS_KEY,
        zoom: String(Math.round(map.getZoom())),
        north: String(clamp(b.getNorth(), 90)),
        south: String(clamp(b.getSouth(), 90)),
        east: String(clamp(b.getEast(), 180)),
        west: String(clamp(b.getWest(), 180)),
      });
      try {
        const resp = await fetch(`${API}/tile/v1/viewport?${q}`);
        if (!resp.ok) return;
        const { copyright } = (await resp.json()) as { copyright?: string };
        if (map.hasLayer(layer)) show(copyright ? `Google Maps · ${copyright}` : "Google Maps");
      } catch {
        /* keep the last copyright line */
      }
    }, 400);
  };
  layer.on("add", () => {
    show(shown || "Google Maps");
    refresh();
  });
  layer.on("remove", () => {
    if (shown) map.attributionControl.removeAttribution(shown);
    shown = "";
  });
  map.on("moveend", refresh);
  return layer;
}
