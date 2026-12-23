// SPIMIS service worker: opens data collection without a connection.
// Only the collection page and its files are kept. API answers, uploaded files
// and other pages are never stored on the device.
const CACHE = "spimis-shell-v3";
const PAGE = "/monitoring/collect";
const FILES = ["/manifest.webmanifest", "/icon.svg", "/logo.png"];
// On a very weak connection, use the kept copy after this long.
const PATIENCE_MS = 5000;

const isKept = (path) => path.startsWith("/_next/static/") || FILES.includes(path);

/** Keep the page together with the scripts, styles and fonts it refers to. */
async function keepPage() {
  const cache = await caches.open(CACHE);
  const page = await fetch(PAGE, { cache: "no-cache" });
  if (!page.ok) return;
  const html = await page.clone().text();
  const found = (text, base) =>
    [...text.matchAll(/\/_next\/static\/[^"'\\\s)<>]+|url\(["']?([^"')]+)/g)]
      .map((m) => new URL(m[1] || m[0], base))
      .filter((u) => u.origin === self.location.origin && isKept(u.pathname))
      .map((u) => u.href);
  const get = async (href) => {
    const res = (await cache.match(href)) || (await fetch(href));
    if (!res.ok) throw new Error(href);
    await cache.put(href, res.clone());
    return res;
  };
  const files = [...new Set(found(html, self.location.origin))];
  await Promise.all(
    files.map(async (href) => {
      const res = await get(href);
      if (!new URL(href).pathname.endsWith(".css")) return;
      const inner = new Set(found(await res.text(), href));
      await Promise.all([...inner].map((h) => get(h).catch(() => {})));
    }),
  );
  await Promise.all(FILES.map((f) => get(f).catch(() => {})));
  // Last, so a kept page always has its files.
  await cache.put(PAGE, page);
}

self.addEventListener("install", (event) => {
  event.waitUntil(keepPage().catch(() => {}));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

/** Network first; the kept copy when there is no answer in time. */
async function networkFirst(request, key) {
  const network = fetch(request);
  const kept = await caches.match(key);
  if (!kept) return network;
  const late = new Promise((resolve) => setTimeout(() => resolve(kept), PATIENCE_MS));
  return Promise.race([network.catch(() => kept), late]);
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;

  if (request.mode === "navigate") {
    if (/^\/(api|console|media|static)\//.test(url.pathname)) return;
    if (url.pathname === PAGE) {
      event.respondWith(networkFirst(request, PAGE));
      // A new release has new files: renew the kept copy.
      event.waitUntil(keepPage().catch(() => {}));
    } else {
      event.respondWith(
        fetch(request).catch(async () =>
          (await caches.match(PAGE)) ? Response.redirect(PAGE) : Response.error(),
        ),
      );
    }
    return;
  }

  if (isKept(url.pathname)) {
    event.respondWith(
      networkFirst(request, request).then(async (response) => {
        if (response.ok) {
          const copy = response.clone();
          event.waitUntil(caches.open(CACHE).then((c) => c.put(request, copy)).catch(() => {}));
        }
        return response;
      }),
    );
  }
});
