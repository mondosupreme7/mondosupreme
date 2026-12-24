/* Load Firebase after the home screen has started its own requests. */
(function () {
  if (window.firebase && window.MONDO_BOARD_CONFIG) {
    window.__mondoFirebaseReady = true;
    return;
  }
  var srcs = [
    '/board/vendor/firebase/firebase-app-compat.js',
    '/board/vendor/firebase/firebase-auth-compat.js',
    '/board/vendor/firebase/firebase-database-compat.js',
    '/board/vendor/firebase/firebase-app-check-compat.js',
    '/board/config.js',
    '/appcheck.js?v=2'
  ];
  var i = 0;
  function next() {
    if (i >= srcs.length) {
      window.__mondoFirebaseReady = true;
      try { document.dispatchEvent(new Event('mondo-firebase')); } catch (e) {}
      return;
    }
    var script = document.createElement('script');
    script.src = srcs[i++];
    script.onload = next;
    script.onerror = next;
    document.head.appendChild(script);
  }
  next();
})();
