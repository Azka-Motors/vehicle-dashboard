// Vehicles Search Dashboard service worker.
// App shell is cached so the dashboard opens instantly (and offline).
// data/listings.json is always fetched fresh first, falling back to the
// last saved copy when there is no connection.
const CACHE = "vehicle-dashboard-v46";
const SHELL = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await Promise.all(SHELL.map(async (path) => {
      const resp = await fetch(path + "?v=44&t=" + Date.now(), {cache: "no-store"});
      if (resp.ok) await cache.put(path, resp);
    }));
    await self.skipWaiting();
  })());
});
self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET") return;

  if (url.pathname.endsWith("/data/listings.json") || url.pathname.endsWith("/data/facebook.json")) {
    // Network first: always show the newest cars when online.
    event.respondWith(
      fetch(event.request, {cache: "no-store"})
        .then((resp) => {
          if (resp.ok) {
            const copy = resp.clone();
            caches.open(CACHE).then((c) => c.put(url.pathname.endsWith("/data/facebook.json") ? "./data/facebook.json" : "./data/listings.json", copy));
          }
          return resp;
        })
        .catch(() => caches.match(url.pathname.endsWith("/data/facebook.json") ? "./data/facebook.json" : "./data/listings.json"))
    );
    return;
  }

  if (url.origin === self.location.origin) {
    // Network first for the shell so fixes appear immediately;
    // cached copy is only the offline fallback.
    event.respondWith(
      fetch(event.request, {cache: "no-store"})
        .then((resp) => {
          if (resp.ok) {
            const copy = resp.clone();
            caches.open(CACHE).then((c) => c.put(event.request, copy));
          }
          return resp;
        })
        .catch(() => caches.match(event.request, {ignoreSearch: true})
          .then((hit) => hit || (event.request.mode === "navigate"
            ? caches.match("./index.html") : Response.error())))
    );
  }
});
