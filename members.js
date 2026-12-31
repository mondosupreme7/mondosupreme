/* Shared member accounts. Email/password on Firebase, guests stay anonymous. */
(function () {
  'use strict';
  var HANDLE_RE = /^[A-Za-z][A-Za-z0-9_]{1,19}$/;
  var AVATARS = ['alien', 'cat', 'captain', 'chef', 'wizard', 'skater', 'smiley', 'flame'];
  var AVATAR_LABELS = { alien: 'Alien', cat: 'Cyber Cat', captain: 'Cruise Captain', chef: 'Chef', wizard: 'Wizard', skater: 'Skater', smiley: 'Smiley', flame: 'Flame' };
  var COLORS = { k: '#111111', g: '#39ff14', w: '#ffffff', y: '#ffe14a', b: '#2458a6', r: '#e10600', o: '#ff6600', p: '#7a00b4', s: '#c0c0c0', n: '#e8b48a', c: '#7fdfff' };
  var SPRITES = {
    alien: ['..gggg..', '.gwwwwg.', 'gkwkkwkg', 'gwwwwwwg', '.gwwwwg.', '..gggg..', '..g..g..', '.gg..gg.'],
    cat: ['oo....oo', 'ookkkkoo', '.okwwko.', '.okkkko.', '..knnk..', '..knnk..', '..oooo..', '..o..o..'],
    captain: ['bbbbbbbb', 'bwwwwwwb', 'bwkwwkwb', '.bnnnnb.', '..bnnb..', '..nnnn..', '..bbbb..', '..b..b..'],
    chef: ['wwwwwwww', '.wwwwww.', '..nnnn..', '.nnnnnn.', '.nknnkn.', '..nnnn..', '..wwww..', '..w..w..'],
    wizard: ['pppppppp', '.pppppp.', '..pkkp..', '.nnnnnn.', '.nknnkn.', '..nnnn..', '..pppp..', '..p..p..'],
    skater: ['rrrr....', 'rrrrrr..', '..nknn..', '.nnnnn..', '..nnnn..', '.bbbbb..', '..b..b..', '.oo..oo.'],
    smiley: ['..yyyy..', '.yyyyyy.', 'yykyykyy', 'yyyyyyyy', 'yykyykyy', '.ykkkky.', '..yyyy..', '........'],
    flame: ['...rr...', '..roor..', '.roooor.', 'rooyoorr', '.roooor.', '..roor..', '...yy...', '........']
  };
  var SYNC = [
    ['favs', 'mondosupreme.favs.v1', 20000],
    ['grocery', 'mondosupreme.grocery.v1', 40000],
    ['countdown', 'mondosupreme.cruise_countdown.v1', 4000],
    ['pet', 'mondosupreme.pet.v1', 80000],
    ['mmo', 'mondosupreme.mmo.v1', 80000],
    ['fps', 'mondosupreme.fps.v1', 40000],
    ['arcade', 'mondosupreme.arcade.v1', 40000],
    ['weather', 'mondosupreme.weather.v1', 4000],
    ['wordle', 'mondosupreme.wordle.v1', 20000],
    ['packing', 'mondosupreme.packing.v1', 20000]
  ];
  var user = null;
  var profile = null;
  var directory = {};
  var admin = false;
  var adminUid = '';
  var adminRef = null;
  var pushed = '';
  var listening = false;
  var authDialog = null;
  var profileDialog = null;
  var anonTimer = 0;
  var saving = false;
  var authReady = false;
  var stayBoxes = [];
  var persistenceGate = Promise.resolve();
  var idbBlocked = false;
  var persistenceFailed = false;
  var persistenceLogged = false;
  var persistenceFallbackDone = false;
  var STAY_KEY = 'mondosupreme.auth.stay.v1';
  var HANDLE_KEY = 'mondosupreme.auth.handle.v1';
  var HINT_KEY = 'mondosupreme.auth.hint.v1';

  function isOwnerUser(next) {
    return !!(admin && next && next.uid && next.uid === adminUid);
  }
  function publicOnly(row) {
    return {
      handle: row && row.handle || '',
      avatar: row && row.avatar || '',
      status: row && row.status || '',
      member: !!(row && row.member),
      webmaster: !!(row && row.webmaster)
    };
  }
  function isMemberUser(next) {
    return !!(next && next.email);
  }
  function appCheckReady() {
    // appcheck.js marks initializeApp after wrapping it; never initialize before that.
    try { return !!(firebase.initializeApp && firebase.initializeApp._mondoAppCheck); } catch (e) { return false; }
  }
  function bootFirebase() {
    if (typeof firebase === 'undefined' || !window.MONDO_BOARD_CONFIG) return false;
    if (!firebase.apps.length && !appCheckReady()) return false;
    try {
      if (!firebase.apps.length) firebase.initializeApp(window.MONDO_BOARD_CONFIG);
    } catch (e) { return false; }
    return true;
  }
  function avatarSvg(id, size) {
    var rows = SPRITES[id] || SPRITES.smiley;
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 8 8');
    svg.setAttribute('width', String(size || 32));
    svg.setAttribute('height', String(size || 32));
    svg.setAttribute('aria-hidden', 'true');
    svg.classList.add('mava');
    rows.forEach(function (row, y) {
      for (var x = 0; x < row.length; x++) {
        var fill = COLORS[row.charAt(x)];
        if (!fill) continue;
        var rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        rect.setAttribute('x', String(x));
        rect.setAttribute('y', String(y));
        rect.setAttribute('width', '1');
        rect.setAttribute('height', '1');
        rect.setAttribute('fill', fill);
        svg.appendChild(rect);
      }
    });
    return svg;
  }
  function badgeText(uid) {
    var row = directory[uid];
    if (!row) return '';
    if (row.webmaster) return "[★ Webmaster ★]";
    if (row.member) return "[Member]";
    return '';
  }
  function stayOn() {
    return readLocal(STAY_KEY) !== '0';
  }
  function cachedHandle() {
    if (!stayOn()) return '';
    var name = readLocal(HANDLE_KEY);
    return HANDLE_RE.test(name) ? name : '';
  }
  function buttonLabel() {
    var handle = (profile && profile.handle) || '';
    if (!authReady) {
      var state = document.documentElement.getAttribute('data-auth');
      var known = handle || cachedHandle();
      if (known) return known;
      if (state === 'signed-out') return 'Sign In';
      if (state === 'error') return window.__mondoLocalAuth === 'signed-in' ? 'Retry' : 'Sign In';
      return '';
    }
    if (isOwnerUser(user)) return handle || cachedHandle() || 'Webmaster';
    if (isMemberUser(user)) return handle || cachedHandle() || 'Member';
    return 'Sign In';
  }
  function paintButtons() {
    if (!authReady && !buttonLabel()) return;
    var label = buttonLabel();
    (authReady ? ['shellOwner', 'ownerBtn', 'owner'] : ['shellOwner', 'ownerBtn', 'owner', 'shellOwnerDrawer']).forEach(function (id) {
      var btn = document.getElementById(id);
      if (!btn) return;
      var face = btn.querySelector('.nav-label');
      var chip = btn.querySelector('.nav-avatar');
      if (face) {
        face.textContent = label;
        if (chip) {
          var letter = String(label || '').replace(/[^A-Za-z0-9]/g, '').charAt(0);
          chip.textContent = (letter || 'S').toUpperCase();
        }
      } else btn.textContent = label;
      btn.removeAttribute('aria-label');
      var role = btn.getAttribute('role') || '';
      if (role.indexOf('menuitem') === 0) btn.removeAttribute('aria-pressed');
      else btn.setAttribute('aria-pressed', isMemberUser(user) ? 'true' : 'false');
    });
  }
  function refreshMarks() {
    document.querySelectorAll('[data-member-uid]').forEach(function (node) {
      adorn(node, node.getAttribute('data-member-uid'));
    });
  }
  function announce() {
    authReady = true;
    if (isMemberUser(user)) {
      writeLocal(HINT_KEY, '1');
      var name = (profile && profile.handle) || '';
      if (HANDLE_RE.test(name) && stayOn()) {
        writeLocal(HANDLE_KEY, name);
        document.documentElement.setAttribute('data-auth-name', name);
      }
    } else {
      writeLocal(HINT_KEY, '');
      writeLocal(HANDLE_KEY, '');
      document.documentElement.removeAttribute('data-auth-name');
    }
    document.documentElement.setAttribute('data-auth', 'ready');
    paintButtons();
    applyNames();
    refreshMarks();
    document.dispatchEvent(new CustomEvent('mondo-member', {
      detail: { member: isMemberUser(user), owner: isOwnerUser(user), handle: profile && profile.handle || '' }
    }));
    document.dispatchEvent(new CustomEvent('mondo-owner', { detail: { on: isOwnerUser(user) } }));
  }
  function cleanHandle(value) {
    return HANDLE_RE.test(String(value || '').trim()) ? String(value).trim() : '';
  }
  function cleanStatus(value) {
    return String(value || '').replace(/[\r\n]+/g, ' ').trim().slice(0, 80);
  }
  function shortName(handle, max) {
    var text = String(handle || '').replace(/_/g, '').replace(/[^A-Za-z0-9]/g, '');
    if (!/^[A-Za-z]/.test(text)) return '';
    return text.slice(0, max || 16);
  }
  function initials(handle) {
    var text = String(handle || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
    return (text.slice(0, 3) || 'AAA');
  }
  function applyNames() {
    if (!isMemberUser(user) || !profile || !profile.handle) return;
    var handle = profile.handle;
    [
      ['name', handle],
      ['postName', handle],
      ['replyName', handle],
      ['postSeller', handle],
      ['gbName', handle],
      ['askName', handle]
    ].forEach(function (pair) { fill(pair[0], pair[1]); });
    fillDefault('ownerName', shortName(handle, 12) || 'You', ['', 'You']);
    fillDefault('pname', shortName(handle, 16), ['', 'Rookie']);
    fillDefault('heroName', shortName(handle, 16), ['']);
    fillDefault('initials', initials(handle), ['', 'AAA']);
    chipNear('name');
    chipNear('postName');
    chipNear('postSeller');
    chipNear('gbName');
    chipNear('askName');
    chipNear('pname');
    chipNear('heroName');
    chipNear('ownerName');
    try {
      if (!localStorage.getItem('mondosupreme.chat.name')) localStorage.setItem('mondosupreme.chat.name', handle);
    } catch (e) { /* private mode */ }
  }
  function fill(id, value) {
    var el = document.getElementById(id);
    if (!el || !value) return;
    var cur = el.value.trim();
    if (cur && el.dataset.memberFilled === '1' && cur !== el.dataset.memberValue) return;
    if (cur && el.dataset.memberFilled !== '1') return;
    if (cur === value) {
      el.dataset.memberFilled = '1';
      el.dataset.memberValue = value;
      return;
    }
    el.value = value;
    el.dataset.memberFilled = '1';
    el.dataset.memberValue = value;
  }
  function fillDefault(id, value, defaults) {
    var el = document.getElementById(id);
    if (!el || !value) return;
    if (defaults.indexOf(el.value.trim()) >= 0) {
      el.value = '';
      el.dataset.memberFilled = '1';
      el.dataset.memberValue = '';
    }
    fill(id, value);
  }
  function chipNear(id) {
    var el = document.getElementById(id);
    if (!el || !user) return;
    var host = el.parentNode;
    if (!host) return;
    var chip = null;
    for (var i = 0; i < host.children.length; i++) {
      if (host.children[i].classList && host.children[i].classList.contains('member-chip')) chip = host.children[i];
    }
    if (!chip) {
      chip = document.createElement('span');
      chip.className = 'member-chip';
      host.insertBefore(chip, el);
    }
    adorn(chip, user.uid);
  }
  function clearMarks(node) {
    Array.prototype.slice.call(node.children).forEach(function (kid) {
      if (kid.classList && (kid.classList.contains('mava') || kid.classList.contains('mbadge'))) kid.remove();
    });
  }
  function adorn(node, uid) {
    if (!node || !uid) return;
    node.setAttribute('data-member-uid', uid);
    clearMarks(node);
    var row = directory[uid];
    if (!row) return;
    node.insertBefore(avatarSvg(row.avatar, 20), node.firstChild);
    var text = badgeText(uid);
    if (!text) return;
    var badge = document.createElement('span');
    badge.className = 'mbadge' + (row.webmaster ? ' is-web' : '');
    badge.textContent = ' ' + text;
    node.appendChild(badge);
  }
  function readLocal(key) {
    try { return localStorage.getItem(key) || ''; } catch (e) { return ''; }
  }
  function writeLocal(key, value) {
    try {
      if (value) localStorage.setItem(key, value);
      else localStorage.removeItem(key);
      return true;
    } catch (e) { return false; }
  }
  function storageWorks() {
    try {
      localStorage.setItem('__mondo_ps', '1');
      localStorage.removeItem('__mondo_ps');
      return true;
    } catch (e) { return false; }
  }
  function webkitMayEvictIndexedDb() {
    var ua = navigator.userAgent || '';
    if (/FxiOS/i.test(ua)) return true;
    if (/iPhone|iPad|iPod/i.test(ua)) return true;
    return navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1;
  }
  function setStay(on) {
    writeLocal(STAY_KEY, on ? '1' : '0');
    stayBoxes.forEach(function (box) { box.checked = !!on; });
  }
  function failIndexedDbOpen() {
    var listeners = {};
    var req = {
      error: null,
      result: null,
      readyState: 'pending',
      onsuccess: null,
      onerror: null,
      onupgradeneeded: null,
      addEventListener: function (type, fn) { (listeners[type] || (listeners[type] = [])).push(fn); },
      removeEventListener: function () {}
    };
    function fail() {
      req.readyState = 'done';
      req.error = new DOMException('IndexedDB persistence is unavailable', 'UnknownError');
      (listeners.error || []).forEach(function (fn) { try { fn.call(req); } catch (e) {} });
      if (typeof req.onerror === 'function') { try { req.onerror.call(req); } catch (e) {} }
    }
    return { req: req, fail: fail };
  }
  function copyAuthToLocalStorage(realOpen) {
    return new Promise(function (resolve) {
      var finished = false;
      function done() {
        if (finished) return;
        finished = true;
        resolve();
      }
      var timer = setTimeout(done, 1500);
      try {
        var openReq = realOpen('firebaseLocalStorageDb');
        openReq.addEventListener('error', function () { clearTimeout(timer); persistenceFailed = true; done(); });
        openReq.addEventListener('success', function () {
          var db = openReq.result;
          try {
            if (!db.objectStoreNames.contains('firebaseLocalStorage')) {
              db.close();
              clearTimeout(timer);
              done();
              return;
            }
            var getAll = db.transaction(['firebaseLocalStorage'], 'readonly').objectStore('firebaseLocalStorage').getAll();
            getAll.addEventListener('success', function () {
              (getAll.result || []).forEach(function (row) {
                if (!row || typeof row.fbase_key !== 'string' || row.fbase_key.indexOf('authUser') < 0 || row.value == null) return;
                try {
                  if (!localStorage.getItem(row.fbase_key)) localStorage.setItem(row.fbase_key, JSON.stringify(row.value));
                } catch (e) {}
              });
              try { db.close(); } catch (e) {}
              clearTimeout(timer);
              done();
            });
            getAll.addEventListener('error', function () {
              try { db.close(); } catch (e) {}
              clearTimeout(timer);
              done();
            });
          } catch (e) {
            try { db.close(); } catch (e2) {}
            clearTimeout(timer);
            done();
          }
        });
      } catch (e) {
        clearTimeout(timer);
        persistenceFailed = true;
        done();
      }
    });
  }
  function clearFirebaseIndexedDb() {
    try {
      if (typeof indexedDB === 'undefined' || !indexedDB.deleteDatabase) return;
      indexedDB.deleteDatabase('firebaseLocalStorageDb');
    } catch (e) {}
  }
  function indexedDbAvailable() {
    try { return typeof indexedDB !== 'undefined' && !!indexedDB && !!indexedDB.open; }
    catch (e) { return false; }
  }
  function blockFirebaseIndexedDb() {
    if (idbBlocked) return;
    if (!indexedDbAvailable()) { persistenceFailed = true; return; }
    if (!storageWorks()) return;
    var realOpen = indexedDB.open.bind(indexedDB);
    idbBlocked = true;
    persistenceGate = copyAuthToLocalStorage(realOpen).then(function () {
      clearFirebaseIndexedDb();
    });
    indexedDB.open = function (name, version) {
      if (name !== 'firebaseLocalStorageDb') return realOpen(name, version);
      var held = failIndexedDbOpen();
      persistenceGate.then(held.fail);
      return held.req;
    };
  }
  function BrowserLocalPersistence() {
    this.type = 'LOCAL';
    this._shouldAllowMigration = true;
  }
  BrowserLocalPersistence.prototype._isAvailable = function () { return Promise.resolve(storageWorks()); };
  BrowserLocalPersistence.prototype._set = function (key, value) {
    localStorage.setItem(key, JSON.stringify(value));
    return Promise.resolve();
  };
  BrowserLocalPersistence.prototype._get = function (key) {
    try {
      var raw = localStorage.getItem(key);
      return Promise.resolve(raw ? JSON.parse(raw) : null);
    } catch (e) { return Promise.resolve(null); }
  };
  BrowserLocalPersistence.prototype._remove = function (key) {
    localStorage.removeItem(key);
    return Promise.resolve();
  };
  BrowserLocalPersistence.prototype._addListener = function () {};
  BrowserLocalPersistence.prototype._removeListener = function () {};
  function persistenceIsIndexedDb(auth) {
    try {
      var stored = auth._delegate.persistenceManager.persistence;
      return !!(stored && stored.type === 'LOCAL' && typeof stored.pendingWrites === 'number' && !stored.storageRetriever);
    } catch (e) { return false; }
  }
  function forceBrowserLocal(auth) {
    var delegate = auth && auth._delegate;
    if (delegate && typeof delegate.setPersistence === 'function') return delegate.setPersistence(BrowserLocalPersistence);
    return Promise.resolve();
  }
  function sessionWorks() {
    try {
      sessionStorage.setItem('__mondo_ps', '1');
      sessionStorage.removeItem('__mondo_ps');
      return true;
    } catch (e) { return false; }
  }
  function persistenceType(auth) {
    try { return auth._delegate.persistenceManager.persistence.type; } catch (e) { return ''; }
  }
  function logPersistenceFailure() {
    if (persistenceLogged) return;
    persistenceLogged = true;
    var mode = storageWorks() ? 'local storage' : (sessionWorks() ? 'session storage' : 'memory');
    console.warn('IndexedDB persistence is unavailable. Authentication will use ' + mode + '.');
  }
  function fallbackPersistence(auth, modes) {
    // Keep each failure from preventing sign-in.
    var session = Promise.resolve().then(function () {
      if (!sessionWorks()) throw new Error('Session storage is unavailable');
      return auth.setPersistence(modes.SESSION);
    });
    return session.catch(function () {
      return Promise.resolve().then(function () { return auth.setPersistence(modes.NONE); });
    }).catch(function () { /* Firebase keeps in-memory auth if no storage works. */ });
  }
  function notePersistenceFailure() {
    persistenceFailed = true;
    logPersistenceFailure();
    if (persistenceFallbackDone) return;
    try {
      if (!window.firebase || !firebase.apps || !firebase.apps.length || !firebase.auth) return;
      var auth = firebase.auth();
      var modes = firebase.auth.Auth && firebase.auth.Auth.Persistence;
      persistenceFallbackDone = true;
      setTimeout(function () {
        try {
          if (!modes) return;
          // The site deliberately stores staying sign-ins in localStorage.
          // Preserve that storage so returning members remain signed in.
          if (stayOn() && storageWorks() && !persistenceIsIndexedDb(auth) && persistenceType(auth) === 'LOCAL') return;
          if (stayOn() && storageWorks() && persistenceIsIndexedDb(auth)) {
            forceBrowserLocal(auth).then(function () {
              if (persistenceIsIndexedDb(auth)) return fallbackPersistence(auth, modes);
            }).catch(function () { return fallbackPersistence(auth, modes); });
            return;
          }
          if (persistenceType(auth) === 'SESSION' || persistenceType(auth) === 'NONE') {
            if (persistenceType(auth) === 'SESSION' && sessionWorks()) return;
            if (persistenceType(auth) === 'NONE' && !sessionWorks()) return;
          }
          fallbackPersistence(auth, modes);
        } catch (e) { /* leave Firebase's current persistence unchanged */ }
      }, 0);
    } catch (e) {}
  }
  window.addEventListener('unhandledrejection', function (event) {
    var reason = event.reason;
    if (!reason || reason.message !== 'IndexedDB persistence is unavailable') return;
    event.preventDefault();
    notePersistenceFailure();
  });
  function applyPersistence(stay) {
    if (stay && storageWorks()) blockFirebaseIndexedDb();
    return persistenceGate.then(function () {
      if (!bootFirebase()) return Promise.reject(new Error('auth'));
      var auth = firebase.auth();
      var modes = firebase.auth.Auth && firebase.auth.Auth.Persistence;
      if (!modes) return Promise.resolve();
      var fallback = function () {
        notePersistenceFailure();
        return fallbackPersistence(auth, modes);
      };
      if (!stay) {
        return Promise.resolve().then(function () {
          if (!sessionWorks()) throw new Error('Session storage is unavailable');
          return auth.setPersistence(modes.SESSION);
        }).catch(fallback);
      }
      if (!storageWorks()) return fallback();
      // browserLocalPersistence (localStorage). IndexedDB is evicted on Firefox for iOS / WebKit.
      return Promise.resolve().then(function () { return auth.setPersistence(modes.LOCAL); }).then(function () {
        if (!persistenceIsIndexedDb(auth) && !webkitMayEvictIndexedDb()) return;
        return forceBrowserLocal(auth).catch(function (err) {
          if (persistenceIsIndexedDb(auth)) throw err;
        });
      }).catch(function () {
        return Promise.resolve().then(function () { return forceBrowserLocal(auth); });
      }).then(function () {
        if (persistenceIsIndexedDb(auth) && persistenceFailed) return fallback();
      }).catch(fallback);
    });
  }
  function syncSnapshot() {
    var bag = {};
    SYNC.forEach(function (row) { bag[row[0]] = readLocal(row[1]).slice(0, row[2]); });
    return JSON.stringify(bag);
  }
  async function pullSync(data) {
    var changed = false;
    SYNC.forEach(function (row) {
      var remote = data && typeof data[row[0]] === 'string' ? data[row[0]] : '';
      if (!remote || remote.length > row[2]) return;
      if (readLocal(row[1]) !== remote) {
        writeLocal(row[1], remote);
        changed = true;
      }
    });
    pushed = syncSnapshot();
    if (changed && !sessionStorage.getItem('mondo.member.reload')) {
      sessionStorage.setItem('mondo.member.reload', '1');
      location.reload();
    }
  }
  async function pushSync() {
    if (!isMemberUser(user) || !bootFirebase()) return;
    var snap = syncSnapshot();
    if (snap === pushed) return;
    var bag = JSON.parse(snap);
    var updates = {};
    SYNC.forEach(function (row) {
      if (bag[row[0]]) updates['users/' + user.uid + '/' + row[0]] = bag[row[0]];
    });
    updates['users/' + user.uid + '/updatedAt'] = firebase.database.ServerValue.TIMESTAMP;
    try {
      await firebase.database().ref().update(updates);
      pushed = snap;
    } catch (e) { /* rules or offline; local copy remains */ }
  }
  function profilePayload(fields) {
    return {
      handle: fields.handle,
      avatar: AVATARS.indexOf(fields.avatar) >= 0 ? fields.avatar : 'smiley',
      status: cleanStatus(fields.status),
      member: true,
      webmaster: isOwnerUser(user),
      updatedAt: firebase.database.ServerValue.TIMESTAMP
    };
  }
  function waitSaving() {
    return new Promise(function (resolve) {
      (function poll() {
        if (!saving) resolve();
        else setTimeout(poll, 40);
      })();
    });
  }
  async function saveProfile(fields) {
    if (!bootFirebase()) throw new Error('offline');
    var current = firebase.auth().currentUser;
    if (!isMemberUser(current)) throw new Error('guest');
    user = current;
    saving = true;
    try {
      var payload = profilePayload(fields);
      profile = {
        handle: payload.handle,
        avatar: payload.avatar,
        status: payload.status,
        member: true,
        webmaster: !!payload.webmaster
      };
      directory[current.uid] = profile;
      announce();
      await firebase.database().ref('profiles/' + current.uid).update(payload);
      try { await firebase.database().ref('users/' + current.uid).update(payload); } catch (e) { /* private node follows the published rules */ }
    } finally {
      saving = false;
    }
  }
  function listenDirectory() {
    if (listening || !bootFirebase() || !firebase.auth().currentUser) return;
    listening = true;
    firebase.database().ref('profiles').on('value', function (snap) {
      var next = {};
      var raw = snap.val() || {};
      Object.keys(raw).forEach(function (uid) { next[uid] = publicOnly(raw[uid]); });
      if (Object.keys(next).length) {
        directory = next;
        if (user && directory[user.uid] && directory[user.uid].handle) profile = directory[user.uid];
        announce();
      }
    }, function () { /* profiles publish with the new rules */ });
    firebase.database().ref('users').on('value', function (snap) {
      if (directory && Object.keys(directory).length) return;
      var next = {};
      var raw = snap.val() || {};
      Object.keys(raw).forEach(function (uid) { next[uid] = publicOnly(raw[uid]); });
      directory = next;
      if (user && directory[user.uid] && directory[user.uid].handle) profile = directory[user.uid];
      announce();
    }, function () { /* the private user node is not a public directory */ });
  }
  async function loadOwn(next) {
    await waitSaving();
    if (!isMemberUser(next) || !user || user.uid !== next.uid) {
      profile = null;
      announce();
      return;
    }
    try {
      var profSnap = await firebase.database().ref('profiles/' + next.uid).once('value');
      var userSnap = await firebase.database().ref('users/' + next.uid).once('value');
      await waitSaving();
      if (!user || user.uid !== next.uid) return;
      var data = profSnap.val();
      var legacy = userSnap.val() || {};
      if (profile && profile.handle && (!data || !data.handle) && !legacy.handle) {
        announce();
        return;
      }
      if (!data || !data.handle) {
        var handle = cleanHandle(legacy.handle) || suggestHandle(next.email);
        var payload = profilePayload({
          handle: handle,
          avatar: legacy.avatar || 'smiley',
          status: legacy.status || ''
        });
        profile = { handle: payload.handle, avatar: payload.avatar, status: payload.status, member: true, webmaster: !!admin };
        try { await firebase.database().ref('profiles/' + next.uid).update(payload); } catch (err) {}
        try { await firebase.database().ref('users/' + next.uid).update(payload); } catch (err) {}
      } else {
        profile = publicOnly(data);
        profile.webmaster = !!admin;
        if (!!data.webmaster !== !!admin) {
          try { await firebase.database().ref('profiles/' + next.uid + '/webmaster').set(!!admin); } catch (err) {}
        }
      }
      directory[next.uid] = profile;
      await pullSync(legacy);
    } catch (e) {
      if (!profile || !profile.handle) {
        profile = { handle: 'Member', avatar: 'smiley', member: true, webmaster: !!admin };
      }
    }
    announce();
    pushSync();
  }
  function suggestHandle(email) {
    var stem = String(email || '').split('@')[0].replace(/[^A-Za-z0-9_]/g, '');
    if (!/^[A-Za-z]/.test(stem)) stem = 'M' + stem;
    stem = stem.slice(0, 16) || 'Member';
    return HANDLE_RE.test(stem) ? stem : 'Member';
  }
  function ensureGuest() {
    if (!bootFirebase()) return;
    if (window.__mondoChatOwnsAuth) return;
    clearTimeout(anonTimer);
    anonTimer = setTimeout(function () {
      if (window.__mondoChatOwnsAuth) return;
      if (firebase.auth().currentUser) return;
      firebase.auth().signInAnonymously().catch(function () {});
    }, 700);
  }
  function authError(err) {
    var code = String(err && err.code || '').toLowerCase();
    if (code.indexOf('email-already-in-use') >= 0) return 'That email already has an account. Use Sign In.';
    if (code.indexOf('weak-password') >= 0) return 'Use a password of at least 6 characters.';
    if (code.indexOf('invalid-email') >= 0) return 'That email does not look right.';
    if (code.indexOf('wrong-password') >= 0 || code.indexOf('invalid-credential') >= 0 || code.indexOf('user-not-found') >= 0) return 'That email or password is wrong.';
    if (code.indexOf('too-many-requests') >= 0) return 'Too many tries. Wait a minute and try again.';
    if (code.indexOf('permission-denied') >= 0 || code.indexOf('permission_denied') >= 0) return 'The account is in. Publish the latest database rules so the screen name can be saved.';
    return 'That did not work. Check the email and password and try again.';
  }
  function field(label, input) {
    var wrap = document.createElement('label');
    wrap.textContent = label;
    wrap.appendChild(input);
    return wrap;
  }
  function makeInput(type, autocomplete) {
    var input = document.createElement('input');
    input.type = type;
    input.autocomplete = autocomplete;
    input.required = type !== 'text' || autocomplete === 'nickname';
    return input;
  }
  function errNode(id) {
    var node = document.createElement('p');
    node.className = 'member-err';
    node.id = id;
    node.setAttribute('role', 'alert');
    return node;
  }
  function linkErr(input, err, on) {
    if (!input || !err) return;
    var ids = (input.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean);
    var at = ids.indexOf(err.id);
    if (on && at < 0) ids.push(err.id);
    if (!on && at >= 0) ids.splice(at, 1);
    if (ids.length) input.setAttribute('aria-describedby', ids.join(' '));
    else input.removeAttribute('aria-describedby');
  }
  function markInvalid(err, inputs, on) {
    (inputs || []).forEach(function (input) {
      if (!input) return;
      if (on) input.setAttribute('aria-invalid', 'true');
      else input.removeAttribute('aria-invalid');
      linkErr(input, err, on);
    });
  }
  function setTone(err, tone) {
    if (tone === 'ok') {
      err.setAttribute('data-tone', 'ok');
      err.setAttribute('role', 'status');
    } else {
      err.removeAttribute('data-tone');
      err.setAttribute('role', 'alert');
    }
  }
  function clearErr(err, inputs) {
    err.textContent = '';
    markInvalid(err, inputs, false);
    setTone(err, 'err');
  }
  function showErr(err, text, inputs) {
    err.textContent = '';
    markInvalid(err, inputs, !!(inputs && inputs.length));
    setTone(err, 'err');
    var apply = function () { err.textContent = text; };
    if (typeof requestAnimationFrame === 'function') requestAnimationFrame(apply);
    else setTimeout(apply, 0);
  }
  function showOk(err, text) {
    err.textContent = '';
    markInvalid(err, [], false);
    setTone(err, 'ok');
    var apply = function () { err.textContent = text; };
    if (typeof requestAnimationFrame === 'function') requestAnimationFrame(apply);
    else setTimeout(apply, 0);
  }
  function watchInvalid(input, isOk) {
    input.addEventListener('input', function () {
      var ok = isOk ? isOk() : input.checkValidity();
      if (!ok) return;
      input.removeAttribute('aria-invalid');
    });
  }
  function stayControl() {
    var label = document.createElement('label');
    label.className = 'member-stay';
    var box = document.createElement('input');
    box.type = 'checkbox';
    box.checked = stayOn();
    box.addEventListener('change', function () { setStay(box.checked); });
    var text = document.createElement('span');
    text.textContent = 'Stay signed in';
    label.append(box, text);
    stayBoxes.push(box);
    return { label: label, box: box };
  }
  function buildAuth() {
    var dlg = document.createElement('dialog');
    dlg.id = 'memberAuth';
    dlg.className = 'shell-find member-dialog';
    var title = document.createElement('h2');
    title.textContent = "Sign In / Join";
    var tabs = document.createElement('div');
    tabs.className = 'member-tabs';
    var signTab = document.createElement('button');
    signTab.type = 'button';
    signTab.textContent = 'Sign In';
    var joinTab = document.createElement('button');
    joinTab.type = 'button';
    joinTab.textContent = 'Create Account';
    tabs.append(signTab, joinTab);
    var signForm = document.createElement('form');
    var email = makeInput('email', 'email');
    email.name = 'email';
    email.inputMode = 'email';
    email.autocapitalize = 'none';
    email.spellcheck = false;
    var pass = makeInput('password', 'current-password');
    pass.name = 'password';
    var signErr = errNode('memberSignErr');
    var signFields = [email, pass];
    watchInvalid(email);
    watchInvalid(pass);
    var signRow = document.createElement('div');
    signRow.className = 'member-row';
    var signBtn = document.createElement('button');
    signBtn.type = 'submit';
    signBtn.className = 'shell-tool';
    signBtn.textContent = 'Sign In';
    var forgot = document.createElement('button');
    forgot.type = 'button';
    forgot.className = 'shell-tool';
    forgot.textContent = 'Forgot password?';
    signRow.append(signBtn, forgot);
    var signStay = stayControl();
    signForm.append(field('Email', email), field('Password', pass), signStay.label, signErr, signRow);
    var joinForm = document.createElement('form');
    joinForm.hidden = true;
    var jEmail = makeInput('email', 'email');
    jEmail.name = 'email';
    jEmail.inputMode = 'email';
    jEmail.autocapitalize = 'none';
    jEmail.spellcheck = false;
    var jPass = makeInput('password', 'new-password');
    jPass.name = 'new-password';
    jPass.minLength = 6;
    var jHandle = makeInput('text', 'nickname');
    jHandle.maxLength = 20;
    jHandle.required = true;
    jHandle.placeholder = 'e.g. chef_mike';
    var jStatus = makeInput('text', 'off');
    jStatus.required = false;
    jStatus.maxLength = 80;
    jStatus.placeholder = 'Away surfing the network';
    var picker = document.createElement('div');
    picker.className = 'avatar-picker';
    var chosen = 'smiley';
    AVATARS.forEach(function (id) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'avatar-choice';
      btn.dataset.avatar = id;
      btn.setAttribute('aria-pressed', id === chosen ? 'true' : 'false');
      btn.setAttribute('aria-label', AVATAR_LABELS[id]);
      btn.appendChild(avatarSvg(id, 32));
      var cap = document.createElement('span');
      cap.textContent = AVATAR_LABELS[id];
      btn.appendChild(cap);
      btn.addEventListener('click', function () {
        chosen = id;
        picker.querySelectorAll('button').forEach(function (node) {
          node.setAttribute('aria-pressed', node.dataset.avatar === chosen ? 'true' : 'false');
        });
      });
      picker.appendChild(btn);
    });
    var joinErr = errNode('memberJoinErr');
    var joinFields = [jEmail, jPass, jHandle];
    watchInvalid(jEmail);
    watchInvalid(jPass);
    watchInvalid(jHandle, function () { return !!cleanHandle(jHandle.value); });
    var joinBtn = document.createElement('button');
    joinBtn.type = 'submit';
    joinBtn.className = 'shell-tool';
    joinBtn.textContent = "Create Account";
    var joinStay = stayControl();
    joinForm.append(
      field('Email', jEmail),
      field('Password', jPass),
      field('Display name', jHandle),
      field('Status / Away Message (optional)', jStatus)
    );
    var legend = document.createElement('p');
    legend.textContent = 'Avatar';
    joinForm.append(legend, picker, joinStay.label, joinErr, joinBtn);
    function show(which) {
      var signing = which === 'sign';
      signForm.hidden = !signing;
      joinForm.hidden = signing;
      signTab.setAttribute('aria-pressed', signing ? 'true' : 'false');
      joinTab.setAttribute('aria-pressed', signing ? 'false' : 'true');
    }
    signTab.addEventListener('click', function () { show('sign'); });
    joinTab.addEventListener('click', function () { show('join'); });
    show('sign');
    signForm.addEventListener('submit', function (event) {
      event.preventDefault();
      clearErr(signErr, signFields);
      if (!bootFirebase()) { showErr(signErr, 'Sign-in is not available on this page.'); return; }
      signBtn.disabled = true;
      applyPersistence(signStay.box.checked).then(function () {
        return firebase.auth().signInWithEmailAndPassword(email.value.trim(), pass.value);
      }).then(function () {
        pass.value = '';
        clearErr(signErr, signFields);
        dlg.close();
      }, function (err) {
        pass.value = '';
        showErr(signErr, authError(err), signFields);
      }).then(function () { signBtn.disabled = false; });
    });
    forgot.addEventListener('click', function () {
      clearErr(signErr, signFields);
      var to = email.value.trim();
      if (!to) { showErr(signErr, 'Type the email first, then ask for the reset note.', [email]); return; }
      if (!bootFirebase()) return;
      firebase.auth().sendPasswordResetEmail(to).then(function () {
        showOk(signErr, 'Check that inbox for a password reset note.');
      }).catch(function (err) {
        showErr(signErr, authError(err), [email]);
      });
    });
    joinForm.addEventListener('submit', function (event) {
      event.preventDefault();
      clearErr(joinErr, joinFields);
      var handle = cleanHandle(jHandle.value);
      if (!handle) { showErr(joinErr, 'Use a handle of 2 to 20 letters, numbers, and underscores. Start with a letter.', [jHandle]); return; }
      if (!bootFirebase()) { showErr(joinErr, 'Accounts are not available on this page.'); return; }
      saving = true;
      joinBtn.disabled = true;
      applyPersistence(joinStay.box.checked).then(function () {
        return firebase.auth().createUserWithEmailAndPassword(jEmail.value.trim(), jPass.value);
      }).then(function () {
        jPass.value = '';
        return saveProfile({ handle: handle, avatar: chosen, status: jStatus.value });
      }).then(function () {
        clearErr(joinErr, joinFields);
        dlg.close();
      }, function (err) {
        saving = false;
        jPass.value = '';
        showErr(joinErr, authError(err), joinFields);
      }).then(function () { joinBtn.disabled = false; });
    });
    dlg.append(title, tabs, signForm, joinForm);
    document.body.appendChild(dlg);
    armClose(dlg);
    return dlg;
  }
  function armClose(dlg) {
    if (dlg.querySelector('.member-close')) return;
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'member-close';
    btn.setAttribute('aria-label', 'Close');
    btn.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>';
    btn.addEventListener('click', function () { if (typeof dlg.close === 'function') dlg.close(); });
    var title = dlg.querySelector('h2');
    var head = document.createElement('div');
    head.className = 'member-head';
    if (title && title.parentNode === dlg) head.appendChild(title);
    head.appendChild(btn);
    dlg.insertBefore(head, dlg.firstChild);
  }
  function buildProfile() {
    var dlg = document.createElement('dialog');
    dlg.id = 'memberProfile';
    dlg.className = 'shell-find member-dialog';
    var title = document.createElement('h2');
    title.id = 'memberProfileTitle';
    var form = document.createElement('form');
    var handle = makeInput('text', 'nickname');
    handle.maxLength = 20;
    handle.required = true;
    var status = makeInput('text', 'off');
    status.required = false;
    status.maxLength = 80;
    var picker = document.createElement('div');
    picker.className = 'avatar-picker';
    var chosen = 'smiley';
    AVATARS.forEach(function (id) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'avatar-choice';
      btn.dataset.avatar = id;
      btn.setAttribute('aria-label', AVATAR_LABELS[id]);
      btn.appendChild(avatarSvg(id, 32));
      var cap = document.createElement('span');
      cap.textContent = AVATAR_LABELS[id];
      btn.appendChild(cap);
      btn.addEventListener('click', function () {
        chosen = id;
        picker.querySelectorAll('button').forEach(function (node) {
          node.setAttribute('aria-pressed', node.dataset.avatar === chosen ? 'true' : 'false');
        });
      });
      picker.appendChild(btn);
    });
    var err = errNode('memberProfileErr');
    watchInvalid(handle, function () { return !!cleanHandle(handle.value); });
    var row = document.createElement('div');
    row.className = 'member-row';
    var save = document.createElement('button');
    save.type = 'submit';
    save.className = 'shell-tool';
    save.textContent = 'Save profile';
    var out = document.createElement('button');
    out.type = 'button';
    out.className = 'shell-tool';
    out.textContent = 'Sign Out';
    row.append(save, out);
    form.append(field('Display name', handle), field('Status', status), picker, err, row);
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      clearErr(err, [handle]);
      var next = cleanHandle(handle.value);
      if (!next) { showErr(err, 'Use 2 to 20 letters, numbers, and underscores.', [handle]); return; }
      saveProfile({ handle: next, avatar: chosen, status: status.value }).then(function () {
        clearErr(err, [handle]);
        dlg.close();
      }).catch(function () {
        showErr(err, 'The profile stayed on this device. Publish the latest database rules, then save again.', [handle]);
      });
    });
    out.addEventListener('click', function () {
      dlg.close();
      signOut();
    });
    dlg.append(title, form);
    dlg.addEventListener('close', function () {});
    dlg.showProfile = function () {
      title.textContent = isOwnerUser(user) ? ('Webmaster' + (profile && profile.handle ? ': ' + profile.handle : '')) : ((profile && profile.handle) || 'Member');
      handle.value = (profile && profile.handle) || '';
      status.value = (profile && profile.status) || '';
      chosen = profile && AVATARS.indexOf(profile.avatar) >= 0 ? profile.avatar : 'smiley';
      picker.querySelectorAll('button').forEach(function (node) {
        node.setAttribute('aria-pressed', node.dataset.avatar === chosen ? 'true' : 'false');
      });
      clearErr(err, [handle]);
    };
    document.body.appendChild(dlg);
    armClose(dlg);
    return dlg;
  }
  function openAuth() {
    if (!authDialog) authDialog = buildAuth();
    if (typeof authDialog.showModal === 'function' && !authDialog.open) authDialog.showModal();
  }
  function openProfile() {
    if (!profileDialog) profileDialog = buildProfile();
    profileDialog.showProfile();
    if (typeof profileDialog.showModal === 'function' && !profileDialog.open) profileDialog.showModal();
  }
  var retryFocus = false;
  var failureObserver = null;

  function visibleControl(el) {
    if (!el || !el.isConnected || el.disabled) return false;
    if (!el.getClientRects().length) return false;
    var cs = window.getComputedStyle(el);
    return cs.visibility !== 'hidden' && cs.display !== 'none';
  }
  function focusAfterLoad() {
    var dialogs = document.querySelectorAll('dialog[open]');
    var openDialog = dialogs.length ? dialogs[dialogs.length - 1] : null;
    if (openDialog) {
      var inDialog = openDialog.querySelector('h1, h2, input:not([type="hidden"]), button');
      if (visibleControl(inDialog)) {
        focusTarget(inDialog);
        return;
      }
    }
    var ids = ['shellOwnerDrawer', 'shellOwner', 'ownerBtn', 'owner'];
    for (var i = 0; i < ids.length; i++) {
      var el = document.getElementById(ids[i]);
      if (visibleControl(el)) { focusTarget(el); return; }
    }
    var headings = document.querySelectorAll('main h1, h1, main h2, h2');
    for (var j = 0; j < headings.length; j++) {
      if (visibleControl(headings[j])) { focusTarget(headings[j]); return; }
    }
  }
  function focusTarget(el) {
    if (/^H[1-6]$/.test(el.tagName) && !el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1');
    try { el.focus({ preventScroll: true }); } catch (e) { el.focus(); }
  }
  function canRestoreRetryFocus() {
    if (!retryFocus) return false;
    var active = document.activeElement;
    var note = document.getElementById('authLoadError');
    return !active || active === document.body || active === document.documentElement || !!(note && note.contains(active));
  }
  function raiseLoadFailure(note) {
    if (!note || !note.isConnected) return;
    var supported = typeof note.showPopover === 'function';
    var dialogs = document.querySelectorAll('dialog[open]');
    var modal = null;
    for (var i = dialogs.length - 1; i >= 0; i--) {
      try { if (dialogs[i].matches(':modal')) { modal = dialogs[i]; break; } } catch (e) { modal = dialogs[i]; break; }
    }
    // A modal dialog makes content outside it inert. Keep the note inside it
    // so Retry remains usable, and otherwise keep it directly in body.
    var host = modal || document.body;
    var hadFocus = note.contains(document.activeElement);
    try {
      if (supported && note.matches(':popover-open')) note.hidePopover();
    } catch (e) {}
    if (note.parentNode !== host) host.appendChild(note);
    if (supported) {
      try {
        note.setAttribute('popover', 'manual');
        note.showPopover();
      } catch (e) { note.removeAttribute('popover'); }
    } else {
      note.removeAttribute('popover');
    }
    if (hadFocus) {
      var r = document.getElementById('authLoadRetry');
      if (r && !r.disabled) r.focus({ preventScroll: true });
    }
  }
  function clearLoadFailure() {
    var restore = canRestoreRetryFocus();
    var note = document.getElementById('authLoadError');
    if (failureObserver) { failureObserver.disconnect(); failureObserver = null; }
    if (note) note.remove();
    if (restore) {
      retryFocus = false;
      focusAfterLoad();
    } else if (note) {
      retryFocus = false;
    }
  }
  function showLoadFailure() {
    if (!authReady) {
      document.documentElement.setAttribute('data-auth', 'error');
      paintButtons();
      var drawer = document.getElementById('shellOwnerDrawer');
      if (drawer) {
        var face = drawer.querySelector('.nav-label');
        if (face) face.textContent = buttonLabel();
      }
    }
    if (document.getElementById('authLoadError')) {
      var existing = document.getElementById('authLoadRetry');
      if (existing) {
        existing.disabled = false;
        if (canRestoreRetryFocus()) existing.focus({ preventScroll: true });
      }
      return;
    }
    if (!document.body) {
      document.addEventListener('DOMContentLoaded', showLoadFailure, { once: true });
      return;
    }
    var note = document.createElement('div');
    note.id = 'authLoadError';
    note.className = 'auth-load-error';
    note.setAttribute('role', 'status');
    var text = document.createElement('span');
    text.textContent = 'Couldn’t load sign-in.';
    var retry = document.createElement('button');
    retry.type = 'button';
    retry.id = 'authLoadRetry';
    retry.textContent = 'Retry';
    retry.addEventListener('click', function () {
      if (typeof window.mondoLoadFirebase !== 'function') return;
      retryFocus = document.activeElement === retry || note.contains(document.activeElement);
      retry.disabled = true;
      window.mondoLoadFirebase().then(function () {
        clearLoadFailure();
        connect();
      }).catch(showLoadFailure);
    });
    note.appendChild(text);
    note.appendChild(retry);
    document.body.appendChild(note);
    raiseLoadFailure(note);
    if (window.MutationObserver) {
      failureObserver = new MutationObserver(function (records) {
        if (!note.isConnected) return;
        for (var i = 0; i < records.length; i++) {
          var t = records[i].target;
          if (t && t.tagName === 'DIALOG') { raiseLoadFailure(note); break; }
          if (records[i].type === 'childList') {
            var added = records[i].addedNodes;
            for (var j = 0; j < added.length; j++) {
              if (added[j].tagName === 'DIALOG' && added[j].hasAttribute('open')) { raiseLoadFailure(note); return; }
            }
          }
        }
      });
      failureObserver.observe(document.body, { subtree: true, attributes: true, attributeFilter: ['open'], childList: true });
    }
  }
  function showEarlySignedOut() {
    if (authReady || window.__mondoLocalAuth !== 'signed-out') return;
    if (document.documentElement.getAttribute('data-auth') !== 'pending') return;
    document.documentElement.setAttribute('data-auth', 'signed-out');
    paintButtons();
  }
  document.addEventListener('mondo-firebase-error', showLoadFailure);
  document.addEventListener('mondo-firebase', clearLoadFailure);
  document.addEventListener('mondo-auth-probe', showEarlySignedOut);

  function onButton() {
    if (!bootFirebase()) {
      if (typeof window.mondoLoadFirebase === 'function') {
        window.mondoLoadFirebase().then(function () {
          connect();
          if (!bootFirebase()) return;
          if (isMemberUser(firebase.auth().currentUser)) openProfile();
          else openAuth();
        }).catch(showLoadFailure);
      }
      return;
    }
    if (isMemberUser(firebase.auth().currentUser)) openProfile();
    else openAuth();
  }
  function signOut() {
    if (!bootFirebase()) return;
    writeLocal(HINT_KEY, '');
    writeLocal(HANDLE_KEY, '');
    document.documentElement.removeAttribute('data-auth-name');
    clearFirebaseIndexedDb();
    firebase.auth().signOut().then(function () {
      profile = null;
      user = null;
      admin = false;
      adminUid = '';
      if (adminRef) { adminRef.off(); adminRef = null; }
      announce();
      return firebase.auth().signInAnonymously();
    }).catch(function () {});
  }
  function watchAdmin(next) {
    if (adminRef) { adminRef.off(); adminRef = null; }
    admin = false;
    adminUid = next && next.uid || '';
    if (!next || !bootFirebase()) return Promise.resolve(false);
    adminRef = firebase.database().ref('admins/' + next.uid);
    return new Promise(function (resolve) {
      var first = true;
      function finish(on) {
        if (!user || user.uid !== next.uid) return;
        admin = on;
        adminUid = next.uid;
        announce();
        if (first) { first = false; resolve(on); }
      }
      adminRef.on('value', function (snap) { finish(snap.val() === true); }, function () { finish(false); });
    });
  }
  function connect() {
    if (!bootFirebase()) {
      if (connect.waiting) return;
      connect.waiting = true;
      var retry = function () {
        connect.waiting = false;
        connect();
      };
      if (window.__mondoFirebaseReady && typeof window.mondoLoadFirebase === 'function') {
        window.mondoLoadFirebase().then(retry, function () { connect.waiting = false; });
      } else {
        document.addEventListener('mondo-firebase', retry, { once: true });
      }
      return;
    }
    if (connect.wired) return;
    connect.wired = true;
    if (persistenceFailed || !indexedDbAvailable()) {
      persistenceFailed = true;
      // Wait until the initial persistence check has finished.
      persistenceGate.then(function () {
        if (persistenceFailed) notePersistenceFailure();
      });
    }
    firebase.auth().onAuthStateChanged(function (next) {
      clearTimeout(anonTimer);
      if (!persistenceLogged && !storageWorks()) {
        var currentPersistence = persistenceType(firebase.auth());
        if (currentPersistence === 'NONE' || (stayOn() && currentPersistence === 'SESSION')) notePersistenceFailure();
      }
      user = next;
      watchAdmin(next).then(function () {
        if (user !== next) return;
        if (!next) {
          profile = null;
          announce();
          ensureGuest();
          return;
        }
        if (!isMemberUser(next)) {
          profile = null;
          listenDirectory();
          announce();
          return;
        }
        listenDirectory();
        loadOwn(next);
      });
    });
    ensureGuest();
  }
  document.addEventListener('click', function (event) {
    var btn = event.target && event.target.closest && event.target.closest('#ownerBtn, #owner, #shellOwner');
    if (!btn) return;
    event.preventDefault();
    event.stopPropagation();
    event.stopImmediatePropagation();
    onButton();
  }, true);
  window.MONDO_MEMBER = {
    buttonLabel: buttonLabel,
    badgeText: badgeText,
    adorn: adorn,
    avatarSvg: avatarSvg,
    isMember: function () { return isMemberUser(user); },
    isOwner: function () { return isOwnerUser(user); },
    handle: function () { return profile && profile.handle || ''; },
    avatar: function () { return profile && profile.avatar || ''; },
    uid: function () { return user && user.uid || ''; },
    open: onButton,
    signOut: signOut,
    ready: function () { return authReady; }
  };
  function preparePersistence() {
    var early = cachedHandle();
    if (early) {
      document.documentElement.setAttribute('data-auth', 'cached');
      document.documentElement.setAttribute('data-auth-name', early);
    } else {
      document.documentElement.setAttribute('data-auth', 'pending');
    }
    if (stayOn() && storageWorks()) blockFirebaseIndexedDb();
    else if (!indexedDbAvailable()) persistenceFailed = true;
    else if (!storageWorks()) {
      // Observe IndexedDB failures without changing Firebase's access to it.
      try {
        var originalOpen = indexedDB.open.bind(indexedDB);
        indexedDB.open = function (name, version) {
          if (name !== 'firebaseLocalStorageDb') return originalOpen.apply(null, arguments);
          var mark = function () {
            persistenceFailed = true;
            if (connect.wired) notePersistenceFailure();
          };
          try {
            var request = originalOpen.apply(null, arguments);
            request.addEventListener('error', mark);
            return request;
          } catch (e) { mark(); throw e; }
        };
      } catch (e) { persistenceFailed = true; }
    }
  }
  preparePersistence();
  showEarlySignedOut();
  if (window.__mondoFirebaseFailed) showLoadFailure();
  function boot() {
    paintButtons();
    connect();
    setInterval(paintButtons, 400);
    setInterval(applyNames, 1000);
    setInterval(function () { if (isMemberUser(user)) pushSync(); }, 4000);
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) pushSync();
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
