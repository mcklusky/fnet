{% load static %}// FNET Susu service worker.
// static: app files, fonts, icons (stale-while-revalidate; names are hashed in production)
// private: the signed-in field banker's own route pages, so they work with no network. Cleared on sign-out.
// Every other page and all /api/ calls go to the network only: money figures are never served from a cache.
const VERSION = 'v33';
const STATIC = `fnet-static-${VERSION}`, PRIVATE = 'fnet-private';
const PRECACHE = ['/offline/',
  '{% static "css/fnet.css" %}', '{% static "css/ui.css" %}', '{% static "js/field.js" %}', '{% static "js/pwa.js" %}',
  '{% static "img/fnet-logo.png" %}', '{% static "img/logo-256.png" %}', '{% static "img/icon-192.png" %}', '{% static "img/favicon-32.png" %}',
  '{% static "fonts/dm-sans-latin-400-normal.woff2" %}', '{% static "fonts/dm-sans-latin-600-normal.woff2" %}',
  '{% static "fonts/dm-sans-latin-700-normal.woff2" %}', '{% static "fonts/manrope-latin-800-normal.woff2" %}'];
const FIELD_SHELL = ['/field/', '/field/offline-pay/', '/field/accounts.json'];
const FIELD = /^\/field\//, PAY_PAGE = /^\/field\/pay\/\d+\/$/;

async function put(cacheName, req, res) {
  // a redirect means the session ended (login page): never keep that as the route
  if (res.ok && !res.redirected && res.type === 'basic') await (await caches.open(cacheName)).put(req, res.clone());
  return res;
}

self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const c = await caches.open(STATIC);
    await Promise.all(PRECACHE.map(u => fetch(u, { cache: 'reload' }).then(r => r.ok && c.put(u, r)).catch(() => {})));
    // field route for a signed-in officer: best effort, skipped quietly for everyone else
    await Promise.all(FIELD_SHELL.map(u => fetch(u, { credentials: 'same-origin' }).then(r => put(PRIVATE, u, r)).catch(() => {})));
    // no skipWaiting here: the page asks the user before switching, so nobody loses a half-filled form
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k.startsWith('fnet-') && k !== STATIC && k !== PRIVATE) await caches.delete(k);
    await self.clients.claim();
  })());
});

self.addEventListener('message', e => {
  if (e.data === 'skip-waiting') self.skipWaiting();
  if (e.data === 'clear-private') e.waitUntil(caches.delete(PRIVATE));
});

const timeout = ms => new Promise((_, reject) => setTimeout(() => reject(new Error('slow')), ms));

self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return;
  const p = url.pathname;
  if (p.startsWith('/api/') || p.startsWith('/admin/') || p === '/sw.js') return;

  if (p.startsWith('/static/')) {
    e.respondWith((async () => {
      const cached = await caches.match(req);
      const fresh = fetch(req).then(r => put(STATIC, req, r)).catch(() => null);
      return cached || (await fresh) || new Response('', { status: 504 });
    })());
    return;
  }

  if (FIELD.test(p)) {
    // network first so field bankers see fresh figures; fall back to their saved copy after 5 s
    e.respondWith((async () => {
      try { return await put(PRIVATE, req, await Promise.race([fetch(req), timeout(5000)])); }
      catch (_) {
        return (await caches.match(req, { cacheName: PRIVATE }))
          || (PAY_PAGE.test(p) && await caches.match('/field/offline-pay/', { cacheName: PRIVATE }))
          || (req.mode === 'navigate' && await caches.match('/offline/'))
          || new Response('Offline', { status: 503, headers: { 'Content-Type': 'text/plain' } });
      }
    })());
    return;
  }

  if (req.mode === 'navigate') {
    // office pages: always live; the offline page only when there is no network at all
    e.respondWith(fetch(req).catch(async () => (await caches.match('/offline/')) || new Response('Offline', { status: 503 })));
  }
});
