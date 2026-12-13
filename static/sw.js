// Minimal service worker: makes the app installable and keeps the shell
// available offline. Network-first, so a fresh deploy is never masked by a
// stale cache. API calls (including /api/tts audio) are never cached.
const CACHE = "vyapar-voice-shell-v55";
const SHELL = [
  "/",
  "/app",
  "/landing",
  "/demo",
  "/noise-test",
  "/sourcing",
  "/artisan",
  "/schemes",
  "/static/buyer.html",
  "/static/inbox.html",
  "/static/two-sided-demo.html",
  "/static/two-sided-demo.css?v=55",
  "/static/two-sided-demo.js?v=55",
  "/static/buyer.js?v=55",
  "/static/inbox.js?v=55",
  "/static/story_common.js?v=55",
  "/static/story.css?v=55",
  "/static/schemes.js?v=55",
  "/static/artisan.css?v=55",
  "/static/artisan.js?v=55",
  "/static/sourcing.css?v=55",
  "/static/qr.js?v=55",
  "/static/sourcing.js?v=55",
  "/static/styles.css?v=55",
  "/static/call_flow.js?v=55",
  "/static/app.js?v=55",
  "/static/noise_prompts.json",
  "/static/manifest.json",
  "/static/img/crafts/madhubani.jpg",
  "/static/img/crafts/pattachitra.jpg",
  "/static/img/crafts/banarasi.jpg",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);

  if (req.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) {
    return; // let the browser handle it normally
  }

  event.respondWith(
    fetch(req, { cache: "no-cache" })
      .then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((cache) => cache.put(req, copy));
        }
        return res;
      })
      .catch(() => caches.match(req).then((hit) => hit || caches.match("/app")))
  );
});
