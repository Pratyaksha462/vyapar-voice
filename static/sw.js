// Minimal service worker: makes the app installable and keeps the shell
// available offline. Network-first, so a fresh deploy is never masked by a
// stale cache. API calls (including /api/tts audio) are never cached.
const CACHE = "vyapar-voice-shell-v38";
const SHELL = [
  "/",
  "/app",
  "/landing",
  "/demo",
  "/noise-test",
  "/flow-test",
  "/sourcing",
  "/schemes",
  "/static/buyer.html",
  "/static/inbox.html",
  "/static/two-sided-demo.html",
  "/static/two-sided-demo.css?v=38",
  "/static/two-sided-demo.js?v=38",
  "/static/buyer.js?v=38",
  "/static/inbox.js?v=38",
  "/static/story_common.js?v=38",
  "/static/story.css?v=38",
  "/static/schemes.js?v=38",
  "/static/sourcing.css?v=38",
  "/static/qr.js?v=38",
  "/static/sourcing.js?v=38",
  "/static/styles.css?v=38",
  "/static/flow_asr.js?v=38",
  "/static/call_flow.js?v=38",
  "/static/app.js?v=38",
  "/static/noise_prompts.json",
  "/static/manifest.json",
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
