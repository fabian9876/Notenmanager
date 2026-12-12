const VERSION = "v2.4.1";

self.addEventListener("install", (e) => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  // API und Seiten immer frisch aus dem Netzwerk — nie cachen
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/export/") || url.pathname.startsWith("/bilder/") || url.pathname.startsWith("/media/") || e.request.mode === "navigate") {
    e.respondWith(fetch(e.request));
    return;
  }
  e.respondWith(
    caches.match(e.request).then((hit) => hit || fetch(e.request).then((resp) => {
      const copy = resp.clone();
      caches.open(VERSION).then((c) => c.put(e.request, copy));
      return resp;
    }))
  );
});
