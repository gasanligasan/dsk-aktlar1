/* =====================================================================
   Service Worker — akt.stat.gov.az (Oflayn PWA v4.4)
   Yüngül tətbiq qabığını (App Shell) keşləyir; baza hissələri isə
   IndexedDB-də (akt_stat_gov_az_v3) saxlandığı üçün telefon yaddaşı
   ikiqat yüklənmir.
===================================================================== */
const CACHE_NAME = 'dsk-akt-shell-v4-4';
const APP_SHELL = [
  './',
  './index.html',
  './manifest.json',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-maskable-512.png',
  './icons/apple-touch-icon.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(APP_SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Baza fayllarını Cache Storage-də təkrar saxlamırıq (IndexedDB-dədir)
  if (
    url.pathname.endsWith('akt-baza-v3.json') ||
    url.pathname.includes('/data/chunk-') ||
    url.pathname.endsWith('/data/baza-manifest.json')
  ) {
    event.respondWith(fetch(req));
    return;
  }

  // Səhifə keçidləri: Şəbəkə öncəlikli, oflaynda keşdən index.html
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put('./index.html', copy));
          }
          return res;
        })
        .catch(() => caches.match('./index.html'))
    );
    return;
  }

  // Digər statik fayllar: Keş öncəlikli + arxa planda yeniləmə
  event.respondWith(
    caches.match(req).then((cached) => {
      const networkFetch = fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
          }
          return res;
        })
        .catch(() => cached);
      return cached || networkFetch;
    })
  );
});
