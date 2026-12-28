/* App shell for the phone home screen. HTML and JSON are network-first so a publish shows up. */
var CACHE = 'mondo-shell-v62';
var SHELL = [
  '/',
  '/manifest.json',
  '/theme-boot.js?v=4',
  '/firebase-boot.js?v=2',
  '/home.css?v=27',
  '/home.js?v=22',
  '/shell.css?v=39',
  '/shell.js?v=45',
  '/readable.css?v=36',
  '/fonts/inter-latin.woff2',
  '/fonts/newsreader-latin.woff2',
  '/fonts/jetbrains-mono-latin.woff2',
  '/fonts/vt323-latin.woff2',
  '/recipes/styles.css?v=20',
  '/og.png',
  '/icon-192.png',
  '/icon-512.png',
  '/apple-touch-icon.png',
  '/favicon.ico',
  '/hopline/',
  '/hopline/hopline.css?v=6',
  '/hopline/hopline.js?v=7',
  '/vendor/three/r170/three.module.min.js'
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
  /* JSON feeds (stocks, paper) change often, so always try the network first. */
  var json = /\.json$/i.test(url.pathname);
  if (navigate || json) {
    event.respondWith(
      fetch(request).then(function (response) {
        var copy = response.clone();
        caches.open(CACHE).then(function (cache) { cache.put(request, copy); });
        return response;
      }).catch(function () {
        return caches.match(request).then(function (hit) {
          if (hit || !json) return hit || caches.match('/');
          /* Feeds are often fetched with a ?t= cache-buster; reuse the last saved copy offline. */
          return caches.match(request, { ignoreSearch: true });
        });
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
