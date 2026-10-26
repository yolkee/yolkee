// Cache only the page shell: opening the home-screen icon while the Mac is offline shows
// a "Mac offline" notice instead of a Safari error page.
// API requests always go to the network; no task data is cached.
const CACHE = "yolkee-shell-v4";
const SHELL = ["/", "/manifest.webmanifest", "/apple-touch-icon.png", "/icon-192.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.startsWith("/api/")) return;
  if (e.request.mode === "navigate" || SHELL.includes(url.pathname)) {
    e.respondWith(
      fetch(e.request).then(r => {
        if (r.ok && url.pathname === "/") caches.open(CACHE).then(c => c.put("/", r.clone()));
        return r;
      }).catch(() => caches.match(e.request.mode === "navigate" ? "/" : e.request))
    );
  }
});

// Notifications from Yolkee on your Mac (end-to-end encrypted; Apple only relays them).
self.addEventListener("push", e => {
  let m = {};
  try { m = e.data ? e.data.json() : {}; } catch { m = { body: e.data && e.data.text() }; }
  const n = typeof m.badge === "number" ? m.badge : null;   // the +1 on the app icon
  if (self.navigator && self.navigator.setAppBadge) { try { n ? self.navigator.setAppBadge(n) : n === 0 ? self.navigator.clearAppBadge() : self.navigator.setAppBadge(); } catch {} }
  e.waitUntil(self.registration.showNotification(m.title || "Yolkee", {
    body: m.body || "", tag: m.tag || undefined, data: { url: m.url || "/" }, icon: "/icon-192.png", badge: "/icon-192.png",
  }));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  const url = new URL((e.notification.data && e.notification.data.url) || "/", self.location.origin).href;
  if (new URL(url).origin !== self.location.origin) { e.waitUntil(self.clients.openWindow(url)); return; }   // a meeting link: Zoom, Meet…
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(list => {
    for (const c of list) { if ("focus" in c) { c.navigate(url).catch(() => {}); return c.focus(); } }
    return self.clients.openWindow(url);
  }));
});
