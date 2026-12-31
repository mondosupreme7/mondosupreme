/* Deferred Firebase + App Check loader.
   Loads compat SDKs, config, and appcheck once in order on:
   (a) sign-in localStorage/sessionStorage hint (immediate, no signed-out flash),
   (b) explicit window.mondoLoadFirebase() call (sign-in/chat UI),
   (c) first pointerdown/keydown, or post-load idle (requestIdleCallback / setTimeout). */
(function () {
  'use strict';
  var SRCS = [
    '/board/vendor/firebase/firebase-app-compat.js',
    '/board/vendor/firebase/firebase-auth-compat.js',
    '/board/vendor/firebase/firebase-database-compat.js',
    '/board/vendor/firebase/firebase-app-check-compat.js',
    '/board/config.js',
    '/appcheck.js?v=2'
  ];
  var HINT_KEY = 'mondosupreme.auth.hint.v1';
  var HANDLE_KEY = 'mondosupreme.auth.handle.v1';
  var IDLE_DELAY_MS = 3500;
  var loadPromise = null;
  var dispatched = false;
  var idleTimer = null;
  var listenersArmed = false;

  function fireReady() {
    window.__mondoFirebaseReady = true;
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

  function hasStorageAuthKey(store) {
    try {
      for (var i = 0; i < store.length; i++) {
        var k = store.key(i);
        if (k && k.indexOf('firebase:authUser:') === 0) {
          var raw = store.getItem(k);
          if (!raw) continue;
          try {
            var parsed = JSON.parse(raw);
            if (parsed && parsed.uid && parsed.isAnonymous === false) return true;
          } catch (e) {}
        }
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

  function loadFirebase() {
    disarmTriggers();
    if (window.firebase && window.MONDO_BOARD_CONFIG) {
      fireReady();
      if (!loadPromise) loadPromise = Promise.resolve(window.firebase);
      return loadPromise;
    }
    if (loadPromise) return loadPromise;
    loadPromise = new Promise(function (resolve) {
      var i = 0;
      function next() {
        if (i >= SRCS.length) {
          fireReady();
          resolve(window.firebase);
          return;
        }
        var script = document.createElement('script');
        script.src = SRCS[i++];
        script.async = false;
        script.onload = next;
        script.onerror = next;
        document.head.appendChild(script);
      }
      next();
    });
    return loadPromise;
  }

  function onInteract() {
    loadFirebase();
  }

  function scheduleIdle() {
    if (loadPromise) return;
    idleTimer = setTimeout(function () {
      idleTimer = null;
      if (loadPromise) return;
      if (typeof window.requestIdleCallback === 'function') {
        window.requestIdleCallback(function () { loadFirebase(); }, { timeout: 2000 });
      } else {
        loadFirebase();
      }
    }, IDLE_DELAY_MS);
  }

  window.mondoLoadFirebase = loadFirebase;

  if ((window.firebase && window.MONDO_BOARD_CONFIG) || window.__mondoFirebaseReady) {
    loadFirebase();
    return;
  }

  if (hasAuthHint()) {
    loadFirebase();
    return;
  }

  listenersArmed = true;
  window.addEventListener('pointerdown', onInteract, { once: true, passive: true, capture: true });
  window.addEventListener('keydown', onInteract, { once: true, passive: true, capture: true });

  if (document.readyState === 'complete') {
    scheduleIdle();
  } else {
    window.addEventListener('load', scheduleIdle, { once: true });
  }
})();
