/* App shell for the phone home screen. HTML and JSON are network-first so a publish shows up. */
var CACHE = 'mondo-shell-v94';
/* Runtime entries (pages, feeds, other assets) share CACHE with the precached shell but are capped. */
var RUNTIME_MAX_ENTRIES = 80;
var RUNTIME_MAX_BYTES = 16 * 1024 * 1024;
/* Query keys that only exist to defeat HTTP caching; they are dropped from the cache key. */
var BUST_PARAMS = ['t', '_', 'ts', '_t', 'cb', 'nocache', 'timestamp'];
var SHELL = [
  '/',
  '/offline/',
  '/manifest.json',
  '/theme-boot.js?v=4',
  '/firebase-boot.js?v=7',
  '/home.css?v=27',
  '/home.js?v=24',
  '/shell.css?v=41',
  '/shell.js?v=47',
  '/readable.css?v=44',
  '/fonts/inter-latin.woff2',
  '/fonts/newsreader-latin.woff2?v=2',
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
  '/hopline/hopline.js?v=8',
  '/vendor/three/r170/three.module.min.js?v=1'
];

function shellPath(url) {
  var parsed = new URL(url, self.location.origin);
  return parsed.pathname + parsed.search;
}

var SHELL_SET = {};
SHELL.forEach(function (url) { SHELL_SET[url] = true; });

/* One cache key per resource.
   JSON feeds are keyed by path only, so ?t= timestamps and ?v= feed versions share one copy.
   Pages and assets keep ?v= (and other meaningful params) and only drop cache-busters. */
function cacheKey(request) {
  var url = new URL(request.url);
  if (/\.json$/i.test(url.pathname)) {
    return url.search ? url.origin + url.pathname : request;
  }
  var changed = false;
  BUST_PARAMS.forEach(function (name) {
    if (url.searchParams.has(name)) {
      url.searchParams.delete(name);
      changed = true;
    }
  });
  return changed ? url.href : request;
}

/* Only store successful, complete responses (never 404/500 pages or partial 206s). */
function cacheable(response) {
  return !!response && response.ok && response.status !== 206 &&
    response.type !== 'opaque' && response.type !== 'opaqueredirect' && response.type !== 'error';
}

function isShellKey(request) {
  return !!SHELL_SET[shellPath(request.url)];
}

function trimRuntime(cache) {
  return cache.keys().then(function (keys) {
    var runtime = keys.filter(function (key) { return !isShellKey(key); });
    return Promise.all(runtime.map(function (key) {
      return cache.match(key).then(function (res) {
        if (!res) return 0;
        var len = parseInt(res.headers.get('content-length') || '', 10);
        if (len > 0) return len;
        return res.clone().blob().then(function (blob) { return blob.size; }, function () { return 0; });
      });
    })).then(function (sizes) {
      var total = sizes.reduce(function (sum, n) { return sum + n; }, 0);
      var count = runtime.length;
      var drops = [];
      var i = 0;
      /* keys() is insertion order; puts delete first so the front is the oldest write. Keep the newest entry. */
      while (i < runtime.length - 1 && (count > RUNTIME_MAX_ENTRIES || total > RUNTIME_MAX_BYTES)) {
        drops.push(cache.delete(runtime[i]));
        total -= sizes[i];
        count -= 1;
        i += 1;
      }
      return Promise.all(drops);
    });
  });
}

function putRuntime(request, response) {
  if (!cacheable(response)) return Promise.resolve();
  var key = cacheKey(request);
  var copy = response.clone();
  return caches.open(CACHE).then(function (cache) {
    var keyUrl = typeof key === 'string' ? key : key.url;
    if (isShellKey(keyUrl)) {
      /* Precached shell files stay as installed; do not duplicate them. */
      return cache.match(key).then(function (hit) {
        if (hit) return undefined;
        return cache.put(key, copy);
      });
    }
    return cache.delete(key).then(function () {
      return cache.put(key, copy);
    }).then(function () {
      return trimRuntime(cache);
    });
  }).catch(function () {});
}

function matchCached(request, json) {
  var key = cacheKey(request);
  return caches.match(key).then(function (hit) {
    if (hit) return hit;
    if (!json) return caches.match('/offline/');
    /* Feeds are often fetched with a ?t= cache-buster; reuse the last saved copy offline. */
    return caches.match(key, { ignoreSearch: true });
  });
}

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
        event.waitUntil(putRuntime(request, response.clone()));
        return response;
      }).catch(function () {
        return matchCached(request, json);
      })
    );
    return;
  }
  event.respondWith(
    caches.match(cacheKey(request)).then(function (hit) {
      var fresh = fetch(request).then(function (response) {
        if (cacheable(response)) {
          event.waitUntil(putRuntime(request, response.clone()));
        }
        return response;
      }).catch(function () { return hit; });
      return hit || fresh;
    })
  );
});
