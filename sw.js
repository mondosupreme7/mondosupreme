/* App shell for the phone home screen. HTML is network-first so a publish shows up. */
var CACHE = 'mondo-shell-v1';
var SHELL = [
  '/',
  '/manifest.json',
  '/theme-boot.js?v=2',
  '/firebase-boot.js',
  '/home.css?v=17',
  '/home.js?v=17',
  '/shell.css?v=29',
  '/shell.js?v=34',
  '/readable.css?v=28',
  '/recipes/styles.css?v=12',
  '/og.png',
  '/icon-192.png',
  '/icon-512.png',
  '/apple-touch-icon.png',
  '/favicon.ico'
];

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(CACHE).then(function (cache) {
      return Promise.all(SHELL.map(function (url) {
        return cache.add(url).catch(function () {});
      }));
    }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (key) { return key !== CACHE; }).map(function (key) {
        return caches.delete(key);
      }));
    }).then(function () { return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function (event) {
  var request = event.request;
  if (request.method !== 'GET') return;
  var url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  var accept = request.headers.get('accept') || '';
  var navigate = request.mode === 'navigate' || accept.indexOf('text/html') !== -1;
  if (navigate) {
    event.respondWith(
      fetch(request).then(function (response) {
        var copy = response.clone();
        caches.open(CACHE).then(function (cache) { cache.put(request, copy); });
        return response;
      }).catch(function () {
        return caches.match(request).then(function (hit) { return hit || caches.match('/'); });
      })
    );
    return;
  }
  event.respondWith(
    caches.match(request).then(function (hit) {
      var fresh = fetch(request).then(function (response) {
        if (response && response.ok) {
          var copy = response.clone();
          caches.open(CACHE).then(function (cache) { cache.put(request, copy); });
        }
        return response;
      }).catch(function () { return hit; });
      return hit || fresh;
    })
  );
});
