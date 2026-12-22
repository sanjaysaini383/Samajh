/* Samajh service worker: the app shell is cached for offline use; Lesson Packs, learner state and
   unsent events live in IndexedDB; API calls always go to the network. Bump CACHE_NAME when shell
   files change. */
const CACHE_NAME = 'samajh-shell-v9';
const SHELL = [
  '/', '/index.html', '/manifest.webmanifest',
  '/css/styles.css', '/fonts/fonts.css',
  '/fonts/bricolage-latin-500-800.woff2', '/fonts/inter-latin-400-700.woff2',
  '/fonts/mukta-devanagari-400.woff2', '/fonts/mukta-devanagari-500.woff2', '/fonts/mukta-devanagari-700.woff2',
  '/fonts/mukta-latin-400.woff2', '/fonts/mukta-latin-500.woff2', '/fonts/mukta-latin-700.woff2',
  '/js/app.js', '/js/api.js', '/js/store.js', '/js/i18n.js', '/js/speech.js',
  '/js/session.js', '/js/reader.js', '/js/ask.js', '/js/teacher.js',
  '/js/learner.js', '/js/events.js', '/js/check.js', '/js/placement.js', '/js/progress.js', '/js/pilot.js',
  '/js/pack.js', '/js/icons.js',
  '/icons/icon-192.png', '/icons/icon-512.png', '/icons/favicon-32.png', '/icons/apple-touch-icon.png',
];

self.addEventListener('install', (event) => {
  // cache: 'reload' bypasses the browser's HTTP cache, so a new shell never re-caches stale files.
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL.map((u) => new Request(u, { cache: 'reload' })))).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return; // network only; the app falls back to IndexedDB

  if (event.request.mode === 'navigate') {
    event.respondWith(fetch(event.request).catch(() => caches.match('/index.html')));
    return;
  }

  event.respondWith(
    caches.open(CACHE_NAME).then(async (cache) => {
      const cached = await cache.match(event.request);
      const network = fetch(event.request, { cache: 'no-cache' })
        .then((resp) => { if (resp && resp.ok) cache.put(event.request, resp.clone()); return resp; })
        .catch(() => undefined);
      return cached || (await network) || Response.error();
    })
  );
});
