/**
 * TerraSentinel Minimal Safe Service Worker
 * - Never caches /api/* requests (live backend/telemetry must stay fresh)
 * - Never intercepts non-GET or cross-origin requests (Leaflet tiles / Open-Meteo / CDNs)
 * - Network-first for HTML navigation with cache fallback
 * - Stale-while-revalidate for local shell assets
 */

const CACHE_NAME = 'terrasentinel-shell-v2';
const SHELL_ASSETS = [
  '/assets/emblem.svg',
  '/api.js',
  '/app.js',
  '/styles.css',
  '/manifest.json',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.allSettled(SHELL_ASSETS.map((url) => cache.add(url)))
    )
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  let url;
  try {
    url = new URL(request.url);
  } catch (_) {
    return;
  }

  // Skip cross-origin requests (tiles, Open-Meteo, Nominatim, fonts, CDNs)
  if (url.origin !== self.location.origin) return;

  // Never cache API endpoints
  if (url.pathname.startsWith('/api/') || url.pathname === '/openapi.json' || url.pathname === '/docs') {
    return;
  }

  // Navigation requests: network-first, fall back to cached copy if offline
  if (request.mode === 'navigate' || url.pathname.endsWith('.html')) {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response && response.ok && response.type === 'basic') {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy)).catch(() => {});
          }
          return response;
        })
        .catch(() => caches.match(request).then((cached) => cached || caches.match('/index.html')))
    );
    return;
  }

  // Same-origin static assets: stale-while-revalidate
  event.respondWith(
    caches.match(request).then((cached) => {
      const fetchPromise = fetch(request)
        .then((response) => {
          if (response && response.ok && response.type === 'basic') {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy)).catch(() => {});
          }
          return response;
        })
        .catch(() => cached);
      return cached || fetchPromise;
    })
  );
});
