/* Tide fallback for mondosupreme.com.
   Wraps NOAA CO-OPS datagetter requests. Order: NOAA, then the same-origin
   copy published daily at /tides/data/<station>.json, then the last good
   NOAA response kept in localStorage. When a fallback is used, a small note
   says how old the data is. When NOAA answers, nothing changes. */
(function () {
  'use strict';
  if (window.MONDO_TIDE) return;

  var PREFIX = 'mondo-tide:';
  var MAX_ENTRIES = 8;
  var MAX_AGE_MS = 8 * 86400000;
  var TIMEOUT_MS = 8000;
  var NOTE_ID = 'tideFallbackNote';
  var fileCache = {};
  var status = null; /* null = NOAA fine; otherwise {savedAt|null} */

  function parseUrl(url) {
    try {
      var u = new URL(url, location.href);
      if (u.hostname !== 'api.tidesandcurrents.noaa.gov') return null;
      var p = u.searchParams;
      return {
        station: p.get('station') || '',
        product: p.get('product') || '',
        interval: p.get('interval') || '',
        begin: p.get('begin_date') || '',
        end: p.get('end_date') || '',
        range: p.get('range') || ''
      };
    } catch (e) { return null; }
  }

  function keyFor(q) {
    return PREFIX + q.station + ':' + q.product + (q.interval ? ':' + q.interval : '');
  }

  function usable(q, data) {
    if (!data || typeof data !== 'object' || data.error) return false;
    if (q.product === 'predictions') return Array.isArray(data.predictions) && data.predictions.length > 0;
    return Array.isArray(data.data) && data.data.length > 0;
  }

  /* "YYYY-MM-DD HH:MM" in station local time, compared as strings. */
  function stamp(ms) {
    var d = new Date(ms);
    function z(n) { return (n < 10 ? '0' : '') + n; }
    return d.getFullYear() + '-' + z(d.getMonth() + 1) + '-' + z(d.getDate()) + ' ' + z(d.getHours()) + ':' + z(d.getMinutes());
  }
  function ymdMs(s, endOfDay) {
    var m = String(s || '').match(/^(\d{4})(\d{2})(\d{2})$/);
    if (!m) return NaN;
    return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), endOfDay ? 23 : 0, endOfDay ? 59 : 0).getTime();
  }

  /* Cut a stored prediction list down to the window the page asked NOAA for. */
  function slicePredictions(q, rows) {
    if (q.product !== 'predictions') return rows;
    var from = ymdMs(q.begin, false);
    if (!isFinite(from)) return rows;
    var to;
    var end = ymdMs(q.end, true);
    if (isFinite(end)) to = end;
    else if (Number(q.range) > 0) to = from + Number(q.range) * 3600000;
    else to = from + 86400000 - 60000;
    var a = stamp(from);
    var b = stamp(to);
    return rows.filter(function (row) {
      var t = String(row && row.t || '').slice(0, 16);
      return t >= a && t <= b;
    });
  }

  function coversNow(q, rows) {
    if (q.product !== 'predictions') return true;
    var now = stamp(Date.now());
    for (var i = 0; i < rows.length; i++) {
      if (String(rows[i] && rows[i].t || '').slice(0, 16) >= now) return true;
    }
    return false;
  }

  /* ---- localStorage, bounded ---- */
  function store() {
    try { return window.localStorage; } catch (e) { return null; }
  }
  function readStore(q) {
    var ls = store();
    if (!ls) return null;
    try {
      var raw = ls.getItem(keyFor(q));
      if (!raw) return null;
      var entry = JSON.parse(raw);
      if (!entry || !entry.savedAt || !entry.data) return null;
      if (Date.now() - entry.savedAt > MAX_AGE_MS) return null;
      return entry;
    } catch (e) { return null; }
  }
  function prune() {
    var ls = store();
    if (!ls) return;
    try {
      var items = [];
      for (var i = 0; i < ls.length; i++) {
        var k = ls.key(i);
        if (!k || k.indexOf(PREFIX) !== 0) continue;
        var at = 0;
        try { at = Number(JSON.parse(ls.getItem(k)).savedAt) || 0; } catch (e) { at = 0; }
        items.push({ k: k, at: at });
      }
      items.sort(function (a, b) { return b.at - a.at; });
      items.forEach(function (item, idx) {
        if (idx >= MAX_ENTRIES || Date.now() - item.at > MAX_AGE_MS) ls.removeItem(item.k);
      });
    } catch (e) {}
  }
  function writeStore(q, data) {
    var ls = store();
    if (!ls) return;
    try {
      ls.setItem(keyFor(q), JSON.stringify({ savedAt: Date.now(), data: data }));
    } catch (e) {
      prune();
      try { ls.setItem(keyFor(q), JSON.stringify({ savedAt: Date.now(), data: data })); } catch (e2) {}
    }
    prune();
  }

  /* ---- same-origin daily copy ---- */
  function loadFile(station) {
    if (!fileCache[station]) {
      fileCache[station] = fetch('/tides/data/' + encodeURIComponent(station) + '.json', { cache: 'no-cache' })
        .then(function (res) { if (!res.ok) throw new Error('file'); return res.json(); })
        .catch(function () { return null; });
    }
    return fileCache[station];
  }
  function fromFile(q) {
    return loadFile(q.station).then(function (file) {
      if (!file || String(file.station) !== String(q.station)) return null;
      var bucket = q.product === 'predictions' ? (file.predictions || {})[q.interval || 'h'] : (file.observations || {})[q.product];
      if (!bucket) return null;
      var savedAt = Date.parse(bucket.savedAt || file.generated || '') || 0;
      var data;
      if (q.product === 'predictions') {
        var rows = slicePredictions(q, bucket.predictions || []);
        data = { predictions: rows };
      } else {
        data = { metadata: file.metadata, data: bucket.data || [] };
      }
      if (!usable(q, data) || !coversNow(q, data.predictions || [])) return null;
      return { data: data, savedAt: savedAt };
    });
  }

  function fromStore(q) {
    var entry = readStore(q);
    if (!entry) return null;
    var data = entry.data;
    if (q.product === 'predictions') {
      var rows = slicePredictions(q, data.predictions || []);
      data = { predictions: rows };
    }
    if (!usable(q, data) || !coversNow(q, data.predictions || [])) return null;
    return { data: data, savedAt: entry.savedAt };
  }

  /* ---- note ---- */
  function ageText(savedAt) {
    if (!savedAt) return '';
    var mins = Math.max(0, Math.round((Date.now() - savedAt) / 60000));
    if (mins < 60) return mins + ' min ago';
    var hours = Math.round(mins / 60);
    if (hours < 48) return hours + ' h ago';
    return Math.round(hours / 24) + ' days ago';
  }
  function noteText() {
    if (!status) return '';
    if (status.savedAt) return 'Tide data from ' + ageText(status.savedAt) + '. NOAA is not responding.';
    return 'Tide data is unavailable. NOAA is not responding.';
  }
  function anchor() {
    var ids = ['tideChart', 'tideNote', 'pierTide', 'callFresh', 'porchTape', 'homeTideRow', 'wxTide'];
    for (var i = 0; i < ids.length; i++) {
      var n = document.getElementById(ids[i]);
      if (!n) continue;
      if ((ids[i] === 'wxTide' || ids[i] === 'homeTideRow') && n.hidden) continue;
      if (ids[i] === 'porchTape') return n;
      if (ids[i] === 'homeTideRow') return n;
      return n;
    }
    return null;
  }
  function renderNote() {
    if (!status || !document.body) return;
    var note = document.getElementById(NOTE_ID);
    var text = noteText();
    if (!note) {
      var at = anchor();
      if (!at) return;
      note = document.createElement('p');
      note.id = NOTE_ID;
      note.className = 'tide-fallback-note';
      note.setAttribute('role', 'status');
      if (at.id === 'tideChart' && at.parentNode) { at.parentNode.insertBefore(note, at); return finish(note, text); }
      if (at.id === 'homeTideRow' && at.parentNode) at.parentNode.insertBefore(note, at.nextSibling);
      else at.insertAdjacentElement('afterend', note);
    }
    finish(note, text);
  }
  function finish(note, text) {
    if (note.textContent !== text) note.textContent = text;
  }
  function clearNote() {
    var note = document.getElementById(NOTE_ID);
    if (note && note.parentNode) note.parentNode.removeChild(note);
  }
  function markFallback(savedAt) {
    /* Keep the oldest saved time so the note never overstates freshness. */
    if (!status || (status.missing && savedAt)) status = { savedAt: savedAt || 0 };
    else if (savedAt && (!status.savedAt || savedAt < status.savedAt)) status.savedAt = savedAt;
    scheduleNote();
  }
  function markMissing() {
    if (!status) status = { savedAt: 0, missing: true };
    scheduleNote();
  }
  var scheduled = false;
  function scheduleNote() {
    if (scheduled) return;
    scheduled = true;
    setTimeout(function () {
      scheduled = false;
      renderNote();
      /* Pages paint their tide text asynchronously; repaint once more after they settle. */
      setTimeout(renderNote, 1500);
    }, 0);
  }

  /* ---- NOAA ---- */
  function fetchNoaa(url) {
    var ctrl = typeof AbortController === 'function' ? new AbortController() : null;
    var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, TIMEOUT_MS) : null;
    return fetch(url, ctrl ? { signal: ctrl.signal } : undefined).then(function (res) {
      if (!res.ok) {
        var bad = new Error('noaa ' + res.status);
        bad.status = res.status;
        throw bad;
      }
      return res.json();
    }).then(function (data) {
      if (timer) clearTimeout(timer);
      return data;
    }, function (err) {
      if (timer) clearTimeout(timer);
      throw err;
    });
  }

  function fallback(q, originalError) {
    return fromFile(q).then(function (hit) {
      if (!hit) hit = fromStore(q);
      if (hit) {
        markFallback(hit.savedAt);
        return hit.data;
      }
      if (q.product === 'predictions') markMissing();
      throw originalError || new Error('tide unavailable');
    });
  }

  function get(url) {
    var q = parseUrl(url);
    if (!q) return fetch(url).then(function (res) { return res.json(); });
    return fetchNoaa(url).catch(function (err) {
      /* NOAA sometimes answers 400 for a moment. Retry predictions once
         before falling back, so a brief hiccup does not show the note. */
      if (q.product !== 'predictions') throw err;
      if (err && err.status && err.status < 500 && err.status !== 400 && err.status !== 429) throw err;
      return new Promise(function (resolve) { setTimeout(resolve, 700); }).then(function () { return fetchNoaa(url); });
    }).then(function (data) {
      if (data && data.error) {
        /* NOAA answered but has no data for this product. Keep old behavior. */
        return data;
      }
      if (usable(q, data)) writeStore(q, data);
      return data;
    }, function (err) {
      /* A 4xx on an observation is NOAA answering (for example 400 when the
         station has no water level right now). Keep the old behavior.
         Predictions should always exist, so any failure falls back. */
      if (err && err.status && err.status < 500 && q.product !== 'predictions') throw err;
      return fallback(q, err);
    });
  }

  window.MONDO_TIDE = {
    get: get,
    note: noteText,
    status: function () { return status; },
    refreshNote: renderNote,
    clearNote: clearNote
  };
})();
