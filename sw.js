// Vehicles Search Dashboard service worker.
// The dashboard is fetched fresh online and its shell/data are cached for
// offline use.
const CACHE = "vehicle-dashboard-v26";
const SHELL = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys
        .filter((k) => k.startsWith("vehicle-dashboard-") && k !== CACHE)
        .map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET") return;

  if (url.pathname.endsWith("/data/listings.json") || url.pathname.endsWith("/data/facebook.json")) {
    // Network first: always show the newest cars when online.
    event.respondWith(
      fetch(new Request(event.request, {cache: "no-cache"}))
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
    // Serve navigations and the page from the network first so users see
    // published updates immediately; use the last shell copy offline.
    if (event.request.mode === "navigate" || url.pathname.endsWith("/index.html")) {
      event.respondWith(
        fetch(new Request(event.request, {cache: "no-cache"}))
          .then(async (resp) => {
            if (resp.ok) {
              const copy = resp.clone();
              await caches.open(CACHE).then((c) => c.put(event.request, copy));
            }
            return resp;
          })
          .catch(() => caches.match(event.request, {ignoreSearch: true})
            .then((hit) => hit || caches.match("./index.html")))
      );
      return;
    }

    // Cache other shell assets first, refreshing them in the background.
    event.respondWith(
      caches.match(event.request, {ignoreSearch: true}).then((hit) => {
        const refresh = fetch(event.request)
          .then((resp) => {
            if (resp.ok) {
              const copy = resp.clone();
              caches.open(CACHE).then((c) => c.put(event.request, copy));
            }
            return resp;
          })
          .catch(() => hit || (event.request.mode === "navigate"
            ? caches.match("./index.html") : Response.error()));
        return hit || refresh;
      })
    );
  }
});
