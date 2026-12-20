// Artappens service worker: gör appen installerbar och låter den starta utan nät.
// Sidan hämtas alltid från nätet i första hand, så att nya versioner syns direkt;
// den sparade kopian används bara när nätet saknas.
const CACHE = 'artappen-v2';
const SHELL = ['./', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return; // GBIF, kartor m.m. går direkt
  e.respondWith(
    // no-cache: fråga alltid servern om filen ändrats (billigt), så att nya versioner syns direkt
    fetch(e.request, { cache: 'no-cache' })
      .then(res => {
        if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); }
        return res;
      })
      .catch(() => caches.match(e.request, { ignoreSearch: true }).then(r => r || caches.match('./')))
  );
});

// ---- Notiser om favoriter (skickas av worker/notiser.js) ----
self.addEventListener('push', e => {
  let d = {}; try { d = e.data.json(); } catch {}
  e.waitUntil(self.registration.showNotification(d.title || 'Artappen', {
    body: d.body || '', tag: d.tag, renotify: !!d.tag && !d.tyst, silent: !!d.tyst, icon: 'icon-192.png', lang: 'sv', data: { url: d.url || './' },
  }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  // bara adresser inom appen
  const u = new URL(e.notification.data?.url || './', self.registration.scope);
  const url = u.href.startsWith(self.registration.scope) ? u.href : self.registration.scope;
  e.waitUntil((async () => {
    const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    const w = wins.find(c => new URL(c.url).pathname === new URL(self.registration.scope).pathname);
    if (!w) return self.clients.openWindow(url);
    await w.focus().catch(() => {});
    w.postMessage({ visa: new URL(url).hash });
  })());
});
