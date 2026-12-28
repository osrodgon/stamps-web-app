'use strict';

const CACHE_NAME = 'coleccionables-pwa-v2';
const SHELL = [
  './',
  './manifest.json',
  './icons/icon-192.png',
  './icons/icon-512.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key !== CACHE_NAME)
            .map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
});

// The live app talks to the Python server over a websocket, so only the
// installable shell (navigation, manifest and icons) is cached. Everything else
// goes straight to the network to avoid pinning an old Flutter build.
self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  const scopePath = new URL(self.registration.scope).pathname;
  const relative = url.pathname.startsWith(scopePath)
    ? url.pathname.slice(scopePath.length)
    : '';
  // DataDesk is admin HTML served through the frontend container: never keep
  // its pages or static assets in the installable app cache.
  if (
    relative === 'datadesk' ||
    relative.startsWith('datadesk/') ||
    relative.startsWith('static/datadesk/')
  ) return;
  const shellRequest =
    request.mode === 'navigate' ||
    relative === 'manifest.json' ||
    relative.startsWith('icons/');
  if (!shellRequest) return;

  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response && response.ok) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return response;
      })
      .catch(() =>
        caches.match(request).then((hit) => hit || caches.match('./'))
      )
  );
});
