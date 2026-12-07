const CACHE = 'mariane-static-v1';
const ASSETS = ['/static/mariane.css','/static/app.css','/static/app.js','/static/logo.png','/static/favicon.svg','/static/vendor/bootstrap.min.css','/static/vendor/bootstrap.bundle.min.js','/static/vendor/bootstrap-icons.min.css','/static/vendor/fonts/bootstrap-icons.woff2','/static/vendor/fullcalendar.min.js','/static/vendor/fullcalendar-pt-br.js'];
self.addEventListener('install', event => { event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(ASSETS))); self.skipWaiting(); });
self.addEventListener('activate', event => { event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith('mariane-') && key !== CACHE).map(key => caches.delete(key))))); self.clients.claim(); });
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== self.location.origin || !ASSETS.includes(url.pathname)) return;
  event.respondWith(fetch(event.request).then(response => { if (response.ok) { const copy = response.clone(); caches.open(CACHE).then(cache => cache.put(event.request, copy)); } return response; }).catch(() => caches.match(event.request)));
});
