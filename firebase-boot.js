/* Deferred Firebase + App Check loader.
   Loads compat SDKs, config, and appcheck once in order on:
   (a) sign-in localStorage/sessionStorage hint (immediate, no signed-out flash),
   (a2) a non-anonymous firebase:authUser record in IndexedDB (legacy sign-ins
        stored only there): probed asynchronously at startup,
   (b) explicit window.mondoLoadFirebase() call (sign-in/chat UI),
   (c) first pointerdown/keydown, or post-load idle (requestIdleCallback / setTimeout).
   The returned promise resolves only after appcheck.js has run, and rejects
   (clearing the cached promise so a later call retries) if a script fails. */
(function () {
  'use strict';
  var SRCS = [
    '/board/vendor/firebase/firebase-app-compat.js?v=1',
    '/board/vendor/firebase/firebase-auth-compat.js?v=1',
    '/board/vendor/firebase/firebase-database-compat.js?v=1',
    '/board/vendor/firebase/firebase-app-check-compat.js?v=1',
    '/board/config.js?v=1',
    '/appcheck.js?v=2'
  ];
  var HINT_KEY = 'mondosupreme.auth.hint.v1';
  var HANDLE_KEY = 'mondosupreme.auth.handle.v1';
  var IDLE_DELAY_MS = 3500;
  var PROBE_FLAG = '__mondoAuthProbePending';
  var loadPromise = null;
  var dispatched = false;
  var idleTimer = null;
  var listenersArmed = false;
  var probePending = false;
  window.__mondoLocalAuth = 'pending';
  window.__mondoFirebaseFailed = false;
  var nativeOpen = null;
  try {
    if (typeof indexedDB !== 'undefined' && indexedDB && indexedDB.open) nativeOpen = indexedDB.open.bind(indexedDB);
  } catch (e) {}

  function appCheckLoaded() {
    try {
      return !!(window.firebase && window.MONDO_BOARD_CONFIG && firebase.initializeApp && firebase.initializeApp._mondoAppCheck);
    } catch (e) { return false; }
  }

  function fireReady() {
    window.__mondoFirebaseReady = true;
    window.__mondoFirebaseFailed = false;
    if (dispatched) return;
    dispatched = true;
    try { document.dispatchEvent(new Event('mondo-firebase')); } catch (e) {}
  }

  function disarmTriggers() {
    if (idleTimer != null) {
      clearTimeout(idleTimer);
      idleTimer = null;
    }
    if (!listenersArmed) return;
    listenersArmed = false;
    window.removeEventListener('pointerdown', onInteract, true);
    window.removeEventListener('keydown', onInteract, true);
  }

  function isMemberRecord(value) {
    if (typeof value === 'string') {
      try { value = JSON.parse(value); } catch (e) { return false; }
    }
    return !!(value && value.uid && value.isAnonymous === false);
  }

  function hasStorageAuthKey(store) {
    try {
      for (var i = 0; i < store.length; i++) {
        var k = store.key(i);
        if (k && k.indexOf('firebase:authUser:') === 0 && isMemberRecord(store.getItem(k))) return true;
      }
    } catch (e) {}
    return false;
  }

  function hasAuthHint() {
    try {
      if (localStorage.getItem(HINT_KEY) === '1') return true;
      if (localStorage.getItem(HANDLE_KEY)) return true;
    } catch (e) {}
    return hasStorageAuthKey(window.localStorage) || hasStorageAuthKey(window.sessionStorage);
  }

  function setHint() {
    try { localStorage.setItem(HINT_KEY, '1'); } catch (e) {}
  }

  function endProbe() {
    if (!probePending) return;
    probePending = false;
    try { window[PROBE_FLAG] = false; } catch (e) {}
    try { document.dispatchEvent(new Event('mondo-auth-probe')); } catch (e) {}
  }

  /* Reads firebaseLocalStorageDb/firebaseLocalStorage without creating it.
     Resolves true when a non-anonymous authUser record exists. Never rejects. */
  function probeIndexedDb() {
    return new Promise(function (resolve) {
      var settled = false;
      function done(found) {
        if (settled) return;
        settled = true;
        resolve(!!found);
      }
      var timer = setTimeout(function () { done(false); }, 1500);
      try {
        if (!nativeOpen) { clearTimeout(timer); done(false); return; }
        readDb();
      } catch (e) {
        clearTimeout(timer);
        done(false);
      }
      function readDb() {
        try {
          var req = nativeOpen('firebaseLocalStorageDb');
          req.addEventListener('upgradeneeded', function () {
            // The database did not exist; abort so this probe does not create it.
            try { req.transaction.abort(); } catch (e) {}
          });
          req.addEventListener('error', function () { clearTimeout(timer); done(false); });
          req.addEventListener('success', function () {
            var db = req.result;
            try {
              if (!db.objectStoreNames.contains('firebaseLocalStorage')) {
                db.close();
                clearTimeout(timer);
                done(false);
                return;
              }
              var store = db.transaction(['firebaseLocalStorage'], 'readonly').objectStore('firebaseLocalStorage');
              var keysReq = store.getAllKeys();
              var valsReq = store.getAll();
              valsReq.addEventListener('success', function () {
                var found = false;
                var keys = keysReq.result || [];
                var vals = valsReq.result || [];
                for (var i = 0; i < vals.length; i++) {
                  var row = vals[i];
                  var key = row && typeof row.fbase_key === 'string' ? row.fbase_key : keys[i];
                  var value = row && row.value !== undefined ? row.value : row;
                  if (typeof key === 'string' && key.indexOf('firebase:authUser:') === 0 && isMemberRecord(value)) {
                    found = true;
                    break;
                  }
                }
                try { db.close(); } catch (e) {}
                clearTimeout(timer);
                done(found);
              });
              valsReq.addEventListener('error', function () {
                try { db.close(); } catch (e) {}
                clearTimeout(timer);
                done(false);
              });
            } catch (e) {
              try { db.close(); } catch (e2) {}
              clearTimeout(timer);
              done(false);
            }
          });
        } catch (e) {
          clearTimeout(timer);
          done(false);
        }
      }
    });
  }

  function scriptPresent(src) {
    var path = src.split('?')[0];
    var list = document.querySelectorAll('script[src]');
    for (var i = 0; i < list.length; i++) {
      var s = list[i].getAttribute('src') || '';
      try { s = new URL(s, location.href).pathname; } catch (e) { s = s.split('?')[0]; }
      if (s === path && list[i].getAttribute('data-mondo-loaded') === '1') return true;
    }
    return false;
  }

  function loadFirebase() {
    if (loadPromise) return loadPromise;
    disarmTriggers();
    if (appCheckLoaded()) {
      fireReady();
      loadPromise = Promise.resolve(window.firebase);
      return loadPromise;
    }
    var promise = new Promise(function (resolve, reject) {
      var i = 0;
      function fail(src) {
        if (loadPromise === promise) loadPromise = null;
        window.__mondoFirebaseFailed = true;
        // Allow another interaction or the Retry button to try again.
        armInteractions();
        try { document.dispatchEvent(new Event('mondo-firebase-error')); } catch (e) {}
        reject(new Error('Failed to load ' + src));
      }
      function next() {
        if (i >= SRCS.length) {
          if (!appCheckLoaded()) {
            fail('appcheck.js');
            return;
          }
          fireReady();
          resolve(window.firebase);
          return;
        }
        var src = SRCS[i++];
        if (scriptPresent(src)) {
          next();
          return;
        }
        var script = document.createElement('script');
        script.src = src;
        script.async = false;
        script.onload = function () {
          script.setAttribute('data-mondo-loaded', '1');
          next();
        };
        script.onerror = function () {
          try { script.parentNode.removeChild(script); } catch (e) {}
          fail(src);
        };
        document.head.appendChild(script);
      }
      next();
    });
    loadPromise = promise;
    return promise;
  }

  function onInteract() {
    loadFirebase().catch(function () {});
  }

  function scheduleIdle() {
    if (loadPromise) return;
    idleTimer = setTimeout(function () {
      idleTimer = null;
      if (loadPromise) return;
      if (typeof window.requestIdleCallback === 'function') {
        window.requestIdleCallback(function () { loadFirebase().catch(function () {}); }, { timeout: 2000 });
      } else {
        loadFirebase().catch(function () {});
      }
    }, IDLE_DELAY_MS);
  }

  function armInteractions() {
    if (loadPromise || listenersArmed) return;
    listenersArmed = true;
    window.addEventListener('pointerdown', onInteract, { once: true, passive: true, capture: true });
    window.addEventListener('keydown', onInteract, { once: true, passive: true, capture: true });
  }

  function armDeferred() {
    if (loadPromise || listenersArmed) return;
    armInteractions();
    if (document.readyState === 'complete') {
      scheduleIdle();
    } else {
      window.addEventListener('load', scheduleIdle, { once: true });
    }
  }

  window.mondoLoadFirebase = loadFirebase;

  /* Resolves with the signed-in Firebase user (anonymous or member) once
     mondoLoadFirebase() has resolved (App Check ready) and auth has a user.
     No timeout: it keeps waiting while anonymous sign-in is still pending.
     Rejects only if the loader rejects, so callers keep their queue and call
     again after Retry or the next trigger (the loader clears its cached
     promise on failure, so a later call retries the load). */
  function whenAuthed() {
    return loadFirebase().then(function () {
      return new Promise(function (resolve, reject) {
        var auth;
        try { auth = window.firebase && firebase.auth && firebase.auth(); } catch (e) { auth = null; }
        if (!auth) { reject(new Error('Firebase auth unavailable')); return; }
        if (auth.currentUser) { resolve(auth.currentUser); return; }
        var off = auth.onAuthStateChanged(function (user) {
          if (!user) return;
          setTimeout(function () { try { off(); } catch (e) {} }, 0);
          resolve(user);
        });
      });
    });
  }
  window.mondoWhenAuthed = whenAuthed;

  if (appCheckLoaded() || window.__mondoFirebaseReady) {
    loadFirebase().catch(function () {});
    return;
  }

  if (hasAuthHint()) {
    window.__mondoLocalAuth = 'signed-in';
    loadFirebase().catch(function () {});
    return;
  }

  // Legacy sign-ins may live only in IndexedDB. Probe it before deciding to defer.
  probePending = true;
  try { window[PROBE_FLAG] = true; } catch (e) {}
  probeIndexedDb().then(function (found) {
    window.__mondoLocalAuth = found || hasAuthHint() ? 'signed-in' : 'signed-out';
    if (found) {
      setHint();
      loadFirebase().catch(function () {});
    }
    endProbe();
    if (!found && !loadPromise) armDeferred();
  }, function () {
    window.__mondoLocalAuth = hasAuthHint() ? 'signed-in' : 'signed-out';
    endProbe();
    if (!loadPromise) armDeferred();
  });
})();
