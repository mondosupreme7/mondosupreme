(function () {
  'use strict';
  function syncTitles() {
    var retro = document.documentElement.getAttribute('data-theme') === 'retro';
    document.querySelectorAll('.wx-clean-title').forEach(function (node) {
      if (retro) node.setAttribute('hidden', '');
      else node.removeAttribute('hidden');
    });
    document.querySelectorAll('.wx-retro-title').forEach(function (node) {
      if (retro) node.removeAttribute('hidden');
      else node.setAttribute('hidden', '');
    });
  }
  syncTitles();
  if (window.MutationObserver) {
    new MutationObserver(syncTitles).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  }
  var KEY = 'mondosupreme.weather.v1';
  var PORT = { lat: 28.4103, lon: -80.6188, name: 'Port Canaveral' };
  var FLORIDA = [[24.4, -87.7], [31.1, -79.9]];
  var PRESETS = [
    { id: 'cocoa', label: 'Cocoa (32927)', q: '32927', name: 'Cocoa, FL', lat: 28.38612, lon: -80.742, zoom: 10 },
    { id: 'port', label: 'Port Canaveral', q: 'Port Canaveral', name: 'Port Canaveral, FL', lat: 28.4103, lon: -80.6188, zoom: 11 },
    { id: 'orlando', label: 'Orlando', q: 'Orlando', name: 'Orlando, FL', lat: 28.5383, lon: -81.3792, zoom: 10 },
    { id: 'miami', label: 'Miami', q: 'Miami', name: 'Miami, FL', lat: 25.7617, lon: -80.1918, zoom: 10 },
    { id: 'cococay', label: 'CocoCay / Nassau', q: 'CocoCay', name: 'CocoCay / Nassau', lat: 25.43, lon: -77.65, zoom: 8 },
    { id: 'caribbean', label: 'Caribbean', q: 'Caribbean', name: 'Caribbean', lat: 18.2, lon: -70.5, zoom: 5 },
    { id: 'us', label: 'Full US', q: 'United States', name: 'United States', lat: 39.8, lon: -98.6, zoom: 4 },
    { id: 'gps', label: 'My Location (GPS)', gps: true }
  ];
  var place = PRESETS[0];
  var placeSaved = false;
  var visitorPlace = false;
  var placeChosen = false;
  var placePending = false;
  var placeReq = 0;
  var searchSeq = 0;
  var gpsSeq = 0;
  var choiceSeq = 0;
  var opacity = 0.7;
  var rainOn = true;
  var nexradOn = true;
  var shipsOn = false;
  var futureOn = true;
  var speedMs = 700;
  var radarCache = null;
  var radarCaches = {};
  var radarSource = 'iem';
  var radarHasFuture = true;
  var autoplay = false; // Start on the latest observation; Play starts the loop.
  var radarToken = 0;
  var map, pin, nexradLayer, shipLayer, shipLoaded = false;
  var frames = [];
  var frameLayers = [];
  var frameIndex = 0;
  var showToken = 0;
  var playing = false;
  var playTimer = 0;
  var music = { ctx: null, timer: 0, step: 0, on: false };
  var CHORDS = [
    [261.63, 329.63, 392.0, 493.88],
    [220.0, 261.63, 329.63, 392.0],
    [293.66, 349.23, 440.0, 523.25],
    [196.0, 246.94, 293.66, 349.23]
  ];

  function $(id) { return document.getElementById(id); }
  function note(text) {
    var el = $('wxRadarNote');
    if (el) el.textContent = text;
  }
  function readHomePlace() {
    try {
      var saved = JSON.parse(localStorage.getItem('mondosupreme.place.v1') || 'null');
      if (!saved || typeof saved !== 'object') return null;
      var lat = Number(saved.lat);
      var lon = Number(saved.lon);
      var name = String(saved.name || '').trim();
      if (!name || !isFinite(lat) || !isFinite(lon)) return null;
      return { id: '', q: '', name: name, lat: lat, lon: lon, zoom: 10 };
    } catch (e) { return null; }
  }
  function readSaved() {
    try {
      var data = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (!data || typeof data !== 'object') return false;
      if (typeof data.opacity === 'number') opacity = Math.min(1, Math.max(0.2, data.opacity));
      rainOn = data.rainviewer !== false;
      nexradOn = data.nexrad !== false;
      shipsOn = data.ships === true;
      futureOn = data.future !== false;
      if (data.speed === 350 || data.speed === 700 || data.speed === 1100) speedMs = data.speed;
      if (typeof data.lat === 'number' && typeof data.lon === 'number') {
        place = {
          id: data.id || '',
          q: String(data.q || data.name || ''),
          name: String(data.name || 'Your location'),
          lat: data.lat,
          lon: data.lon,
          zoom: typeof data.zoom === 'number' ? data.zoom : 10
        };
        placeSaved = true;
        visitorPlace = true;
        return true;
      }
    } catch (e) { /* seed from home, IP, or the default preset */ }
    return false;
  }
  function getJSON(url) {
    var ctrl = new AbortController();
    var timer = setTimeout(function () { ctrl.abort(); }, 7000);
    return fetch(url, { signal: ctrl.signal }).then(function (res) {
      if (!res.ok) throw new Error('status');
      return res.json();
    }).then(function (data) {
      clearTimeout(timer);
      return data;
    }, function (err) {
      clearTimeout(timer);
      throw err;
    });
  }
  function lookupIp() {
    return getJSON('https://ipwho.is/').then(function (data) {
      if (!data || data.success === false) throw new Error('ip');
      var lat = Number(data.latitude);
      var lon = Number(data.longitude);
      var name = String(data.city || data.region || data.country || '').trim();
      if (!name || !isFinite(lat) || !isFinite(lon)) throw new Error('ip');
      return { id: '', q: '', name: name, lat: lat, lon: lon, zoom: 10 };
    });
  }
  function bumpPlace() {
    placeReq += 1;
    return placeReq;
  }
  function placeStamp() {
    return { id: placeReq, lat: place.lat, lon: place.lon };
  }
  function stalePlace(stamp) {
    return !stamp || stamp.id !== placeReq || stamp.lat !== place.lat || stamp.lon !== place.lon;
  }
  function seedPlace() {
    if (readSaved()) {
      bumpPlace();
      return false;
    }
    var home = readHomePlace();
    if (home) {
      place = home;
      visitorPlace = true;
      bumpPlace();
      return false;
    }
    place = {
      id: '',
      q: '',
      name: 'Your location',
      lat: PRESETS[0].lat,
      lon: PRESETS[0].lon,
      zoom: PRESETS[0].zoom,
      keepName: true
    };
    visitorPlace = false;
    placePending = true;
    bumpPlace();
    return true;
  }
  function applyLookupPlace(next, fallback) {
    if (placeChosen) return;
    place = next;
    visitorPlace = !fallback;
    placePending = false;
    if (fallback) place.keepName = true;
    bumpPlace();
    paintPlace();
    movePin(true);
    if (map) {
      if (visitorPlace) map.setView([place.lat, place.lon], place.zoom || 8);
      else showFlorida();
    }
    loadForecast();
    loadMarine();
    loadGlance();
  }
  function lookupAndApply() {
    lookupIp().then(function (found) {
      applyLookupPlace(found, false);
    }, function () {
      applyLookupPlace({
        id: '',
        q: '',
        name: 'Your location',
        lat: PRESETS[0].lat,
        lon: PRESETS[0].lon,
        zoom: PRESETS[0].zoom
      }, true);
    });
  }
  function save() {
    var payload = {
      opacity: opacity,
      rainviewer: rainOn,
      nexrad: nexradOn,
      ships: shipsOn,
      future: futureOn,
      speed: speedMs
    };
    if (placeSaved) {
      payload.id = place.id || '';
      payload.q = place.q;
      payload.name = place.name;
      payload.lat = place.lat;
      payload.lon = place.lon;
      payload.zoom = place.zoom;
    }
    try { localStorage.setItem(KEY, JSON.stringify(payload)); } catch (e) {}
  }
  function compass(deg) {
    if (typeof deg !== 'number' || !isFinite(deg)) return '';
    var names = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
    return names[Math.round(((deg % 360) + 360) % 360 / 45) % 8];
  }
  function miles(lat1, lon1, lat2, lon2) {
    var r = 3958.8;
    var p1 = lat1 * Math.PI / 180;
    var p2 = lat2 * Math.PI / 180;
    var dLat = (lat2 - lat1) * Math.PI / 180;
    var dLon = (lon2 - lon1) * Math.PI / 180;
    var h = Math.sin(dLat / 2) * Math.sin(dLat / 2) + Math.cos(p1) * Math.cos(p2) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * r * Math.asin(Math.min(1, Math.sqrt(h)));
  }
  function sky(code) {
    if (code == null) return '—';
    if (code === 0) return 'Clear';
    if (code <= 3) return 'Cloudy';
    if (code <= 48) return 'Fog';
    if (code <= 67) return 'Rain';
    if (code <= 77) return 'Snow';
    if (code <= 82) return 'Showers';
    return 'Thunder';
  }
  function fact(label, value) {
    var li = document.createElement('li');
    li.textContent = label + ' ' + value;
    return li;
  }
  function clearNode(node) { while (node && node.firstChild) node.removeChild(node.firstChild); }

  function paintPlace() {
    var line = $('wxPlace');
    if (line) line.textContent = place.name + (place.q ? ' · ' + place.q : '');
    var query = $('wxQuery');
    if (query && document.activeElement !== query) query.value = place.q || place.name || '';
    Array.prototype.forEach.call(document.querySelectorAll('#wxPresets .btn'), function (btn) {
      btn.setAttribute('aria-pressed', btn.getAttribute('data-preset') === (place.id || '') ? 'true' : 'false');
    });
  }
  function movePin(recenter) {
    if (!map) return;
    if (!pin) {
      pin = L.circleMarker([place.lat, place.lon], {
        radius: 7, color: '#ff7a00', weight: 2, fillColor: '#ffcc00', fillOpacity: 1
      }).addTo(map);
    } else {
      pin.setLatLng([place.lat, place.lon]);
    }
    if (recenter) map.setView([place.lat, place.lon], place.zoom || 8);
  }
  function showFlorida() {
    if (!map) return;
    map.fitBounds(FLORIDA, { paddingTopLeft: [8, 6], paddingBottomRight: [8, 8], maxZoom: 6, animate: false });
  }
  function applyPlace(next) {
    place = {
      id: next.id || '',
      q: next.q || next.name,
      name: next.name,
      lat: next.lat,
      lon: next.lon,
      zoom: next.zoom || 10
    };
    placeSaved = true;
    visitorPlace = true;
    placeChosen = true;
    placePending = false;
    choiceSeq += 1;
    bumpPlace();
    paintPlace();
    movePin(true);
    save();
    loadForecast();
    loadMarine();
    loadGlance();
  }

  function buildPresets() {
    var box = $('wxPresets');
    PRESETS.forEach(function (preset) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn wx-btn';
      btn.textContent = preset.label;
      btn.setAttribute('data-preset', preset.id);
      btn.addEventListener('click', function () {
        if (preset.gps) {
          locate();
          return;
        }
        applyPlace(preset);
      });
      box.appendChild(btn);
    });
  }
  function locate() {
    if (!navigator.geolocation) {
      note('This browser has no GPS. Search a ZIP instead.');
      return;
    }
    note('Asking for this device’s location…');
    var gpsToken = ++gpsSeq;
    var seenChoice = choiceSeq;
    navigator.geolocation.getCurrentPosition(function (pos) {
      if (gpsToken !== gpsSeq || seenChoice !== choiceSeq) return;
      applyPlace({
        id: 'gps',
        q: 'My Location',
        name: 'My Location',
        lat: pos.coords.latitude,
        lon: pos.coords.longitude,
        zoom: 10
      });
      note('Centered on this device.');
    }, function () {
      if (gpsToken !== gpsSeq || seenChoice !== choiceSeq) return;
      note('Location permission was blocked. Search a ZIP or city instead.');
    }, { enableHighAccuracy: false, timeout: 8000, maximumAge: 60000 });
  }
  function geocode(q) {
    var url = 'https://geocoding-api.open-meteo.com/v1/search?name=' + encodeURIComponent(q) + '&count=5&language=en&format=json';
    return fetch(url).then(function (res) { return res.json(); }).then(function (data) {
      var results = data.results || [];
      if (/^\d{5}$/.test(q)) {
        var zip = results.filter(function (row) {
          return (row.postcodes || []).indexOf(q) >= 0;
        })[0];
        if (zip) return zip;
      }
      return results[0] || null;
    });
  }

  function initMap() {
    map = L.map('map', { minZoom: 2, maxZoom: 14, worldCopyJump: true, fadeAnimation: false });
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap'
    }).addTo(map);
    map.createPane('nexrad');
    map.getPane('nexrad').style.zIndex = 250;
    map.createPane('radar');
    map.getPane('radar').style.zIndex = 260;
    nexradLayer = L.tileLayer('https://iem.weather.im/cache/tile.py/1.0.0/ridge::USCOMP-N0Q-0/{z}/{x}/{y}.png', {
      pane: 'nexrad',
      opacity: opacity,
      maxNativeZoom: 8,
      attribution: 'NEXRAD composite via Iowa Environmental Mesonet'
    });
    if (nexradOn) nexradLayer.addTo(map);
    shipLayer = L.layerGroup();
    movePin(false);
    if (visitorPlace) map.setView([place.lat, place.lon], place.zoom || 8);
    else showFlorida();
    setTimeout(function () {
      map.invalidateSize();
      if (visitorPlace) map.setView([place.lat, place.lon], place.zoom || 8);
      else showFlorida();
    }, 200);
  }

  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function pad4(n) { return ('0000' + n).slice(-4); }
  function align5(ms) {
    var step = 5 * 60 * 1000;
    return Math.floor(ms / step) * step;
  }
  function iemStamp(ms) {
    var d = new Date(ms);
    return String(d.getUTCFullYear()) + pad2(d.getUTCMonth() + 1) + pad2(d.getUTCDate()) + pad2(d.getUTCHours()) + pad2(d.getUTCMinutes());
  }
  function tileUrl(frame, z, x, y) {
    if (frame.source === 'rain') {
      return (frame.host || 'https://tilecache.rainviewer.com') + frame.path + '/256/' + z + '/' + x + '/' + y + '/2/1_1.png';
    }
    var layer = frame.kind === 'forecast'
      ? 'hrrr::REFD-F' + frame.lead + '-' + frame.run
      : 'ridge::USCOMP-N0Q-' + frame.comp;
    return 'https://iem.weather.im/cache/tile.py/1.0.0/' + layer + '/' + z + '/' + x + '/' + y + '.png';
  }
  var RadarTile = L.TileLayer.extend({
    getTileUrl: function (coords) {
      return tileUrl(this.options.frame, coords.z, coords.x, coords.y);
    }
  });
  function probeUrl(url) {
    return new Promise(function (resolve) {
      var img = new Image();
      var done = false;
      function finish(ok) {
        if (done) return;
        done = true;
        resolve(ok);
      }
      img.onload = function () { finish(img.naturalWidth > 0); };
      img.onerror = function () { finish(false); };
      setTimeout(function () { finish(false); }, 6000);
      img.src = url;
    });
  }
  function findLatest() {
    var start = align5(Date.now() - 5 * 60 * 1000);
    function next(i) {
      var ms = start - i * 5 * 60 * 1000;
      if (i >= 8) return Promise.resolve(ms);
      var url = 'https://iem.weather.im/cache/tile.py/1.0.0/ridge::USCOMP-N0Q-' + iemStamp(ms) + '/2/1/1.png';
      return probeUrl(url).then(function (ok) { return ok ? ms : next(i + 1); });
    }
    return next(0);
  }
  function hrrrTile(run, lead) {
    return 'https://iem.weather.im/cache/tile.py/1.0.0/hrrr::REFD-F' + pad4(lead) + '-' + run + '/6/17/26.png';
  }
  function findHrrr() {
    var hour = Date.UTC(new Date().getUTCFullYear(), new Date().getUTCMonth(), new Date().getUTCDate(), new Date().getUTCHours());
    function farthest(run, runMs, lead) {
      if (lead < 15) return Promise.resolve(null);
      return probeUrl(hrrrTile(run, lead)).then(function (ok) {
        if (ok) return { run: run, runMs: runMs, maxLead: lead };
        return farthest(run, runMs, lead - 60);
      });
    }
    function runs(i) {
      if (i > 8) return Promise.resolve(null);
      var runMs = hour - i * 3600000;
      var run = iemStamp(runMs);
      return probeUrl(hrrrTile(run, 60)).then(function (ok) {
        if (!ok) return runs(i + 1);
        var want = Math.round((Date.now() + 6 * 3600000 - runMs) / 60000 / 15) * 15;
        if (want > 18 * 60) want = 18 * 60;
        if (want < 60) want = 60;
        return farthest(run, runMs, want);
      });
    }
    return runs(1);
  }
  function clockLabel(ms) {
    return new Date(ms).toLocaleString('en-US', {
      timeZone: 'America/New_York',
      hour: 'numeric',
      minute: '2-digit'
    });
  }
  function relLabel(ms, anchor) {
    var mins = Math.round((ms - anchor) / 60000);
    if (mins >= -7 && mins <= 7) return 'Now';
    var sign = mins < 0 ? '-' : '+';
    var abs = Math.abs(mins);
    var h = Math.floor(abs / 60);
    var m = abs % 60;
    if (!h) return sign + m + 'm';
    if (!m) return sign + h + 'h';
    return sign + h + 'h ' + m + 'm';
  }
  function obsAnchor() {
    var last = 0;
    frames.forEach(function (frame) { if (frame.kind !== 'forecast') last = frame.time; });
    return last || Date.now();
  }
  function phaseOf(frame) {
    var mins = Math.round((frame.time - Date.now()) / 60000);
    if (frame.kind === 'forecast' || mins > 7) return 'Future';
    if (mins < -7) return 'Past';
    return 'Now';
  }
  function frameCaption(frame) {
    var rel = relLabel(frame.time, Date.now());
    var phase = phaseOf(frame);
    if (frame.kind === 'forecast') return 'Future · ' + clockLabel(frame.time);
    if (rel === 'Now' || phase === 'Now') return 'Now · ' + clockLabel(frame.time);
    return phase + ' · ' + clockLabel(frame.time);
  }
  function durationLabel(mins) {
    if (mins < 60) return mins + ' min';
    var h = Math.floor(mins / 60);
    var m = mins % 60;
    return h + ' hr' + (m ? ' ' + m + ' min' : '');
  }
  function ageLabel(frame) {
    if (frame.kind === 'forecast') {
      var ahead = Math.round((frame.time - Date.now()) / 60000);
      return ahead > 0 ? 'Forecast · in ' + durationLabel(ahead) : 'Forecast';
    }
    var mins = Math.max(0, Math.floor((Date.now() - frame.time) / 60000));
    var label = mins < 1 ? 'Observed just now' : 'Observed ' + durationLabel(mins) + ' ago';
    if (frame.fallback) label += ' · RainViewer';
    else if (Date.now() - latestObservedTime() > 30 * 60000) label += ' · Delayed';
    return label;
  }
  function latestIndex() {
    var latest = -1;
    frames.forEach(function (frame, i) {
      if (frame.kind !== 'forecast' && frame.ok !== false && (latest < 0 || frame.time > frames[latest].time)) latest = i;
    });
    return latest;
  }
  function latestObservedTime() {
    var i = latestIndex();
    return i < 0 ? 0 : frames[i].time;
  }
  function showLatest() {
    var i = latestIndex();
    return showFrame(i < 0 ? 0 : i, true);
  }
  function nextGood(from, dir) {
    if (!frames.length) return 0;
    var step = dir < 0 ? -1 : 1;
    for (var n = 0; n < frames.length; n++) {
      var i = (from + step * n + frames.length * 4) % frames.length;
      if (frames[i].ok !== false) return i;
    }
    return -1;
  }
  function paintChrome() {
    var frame = frames[frameIndex];
    if (!frame) return;
    var caption = frameCaption(frame);
    var forecast = frame.kind === 'forecast';
    var badge = document.querySelector('.wx-live');
    var crt = document.querySelector('.wx-crt');
    var track = $('wxTrack');
    if (badge) {
      badge.textContent = forecast ? 'FORECAST' : 'LIVE';
      badge.classList.toggle('is-forecast', forecast);
    }
    if (crt) crt.classList.toggle('is-forecast', forecast);
    if (track) {
      track.classList.toggle('is-forecast', forecast);
      track.classList.toggle('is-obs', !forecast);
    }
    var stamp = $('wxStamp');
    if (stamp) stamp.textContent = caption;
    var phase = $('wxPhase');
    if (phase) phase.textContent = ageLabel(frame);
    var read = $('wxScrubRead');
    if (read) read.textContent = caption;
    var scrub = $('wxScrub');
    if (scrub) {
      scrub.min = '0';
      scrub.max = String(frames.length - 1);
      scrub.value = String(frameIndex);
      scrub.setAttribute('aria-valuemin', '0');
      scrub.setAttribute('aria-valuemax', String(frames.length - 1));
      scrub.setAttribute('aria-valuenow', String(frameIndex));
      scrub.setAttribute('aria-valuetext', caption);
    }
  }
  function whenReady(layer) {
    if (layer && layer.options && layer.options.noaaImage) {
      return new Promise(function (resolve) {
        var done = false;
        function finish(ok) { if (!done) { done = true; resolve(ok); } }
        layer.once('load', function () { finish(true); });
        layer.once('error', function () { finish(false); });
        layer.setOpacity(0);
        if (!map.hasLayer(layer)) layer.addTo(map);
        setTimeout(function () { finish(true); }, 5000);
      });
    }
    return new Promise(function (resolve) {
      if (!layer) { resolve(false); return; }
      var settled = false;
      var loaded = 0;
      var errors = 0;
      function finish(ok) {
        if (settled) return;
        settled = true;
        layer.off('tileload', onLoad);
        layer.off('tileerror', onErr);
        layer.off('load', onDone);
        resolve(ok);
      }
      function onLoad() { loaded += 1; }
      function onErr() { errors += 1; }
      function onDone() { finish(loaded > 0); }
      layer.on('tileload', onLoad);
      layer.on('tileerror', onErr);
      layer.on('load', onDone);
      layer.setOpacity(0);
      if (!map.hasLayer(layer)) layer.addTo(map);
      setTimeout(function () {
        if (layer.isLoading && layer.isLoading()) return;
        if (loaded > 0) finish(true);
      }, 60);
      setTimeout(function () { finish(loaded > 0); }, 5000);
    });
  }
  function showFrame(index, initial) {
    if (!frames.length) return Promise.resolve();
    var token = ++showToken;
    var dir = index >= frameIndex ? 1 : -1;
    var target = nextGood(index, dir);
    if (target < 0) return Promise.resolve();
    var layer = frameLayers[target];
    syncLiveUnderlay();
    // Keep an already visible frame on screen when playback starts or the slider returns to it.
    if (layer && layer._wxVisible && target === frameIndex && map.hasLayer(layer)) {
      frameLayers.forEach(function (other, i) {
        if (other && i !== target && map.hasLayer(other)) map.removeLayer(other);
      });
      layer.setOpacity(rainOn ? opacity : 0);
      paintChrome();
      return Promise.resolve();
    }
    return whenReady(layer).then(function (ok) {
      if (token !== showToken) return;
      if (!ok) {
        frames[target].ok = false;
        if (layer && map.hasLayer(layer)) map.removeLayer(layer);
        if (initial && latestIndex() >= 0) return showFrame(latestIndex(), true);
        var skip = nextGood(target + dir, dir);
        if (skip < 0) return;
        return showFrame(skip);
      }
      frameIndex = target;
      frameLayers.forEach(function (other, i) {
        if (!other) return;
        if (i === frameIndex) {
          if (!map.hasLayer(other)) other.addTo(map);
          other._wxVisible = true;
          other.setOpacity(rainOn ? opacity : 0);
          if (other.bringToFront) other.bringToFront();
        } else if (map.hasLayer(other)) {
          other._wxVisible = false;
          other.setOpacity(0);
          map.removeLayer(other);
        }
      });
      paintChrome();
    });
  }
  function clearLoop() {
    showToken += 1;
    pause();
    frameLayers.forEach(function (layer) { map.removeLayer(layer); });
    frameLayers = [];
    frames = [];
  }
  function makeLayer(frame) {
    if (frame.image) {
      return L.imageOverlay(frame.image, FLORIDA, {
        opacity: 0,
        pane: 'radar',
        interactive: false,
        noaaImage: true,
        attribution: 'NOAA/NWS radar'
      });
    }
    var credit = frame.source === 'rain'
      ? 'RainViewer'
      : (frame.kind === 'forecast' ? 'NOAA HRRR via Iowa Environmental Mesonet' : 'NEXRAD via Iowa Environmental Mesonet');
    return new RadarTile('', {
      frame: frame,
      pane: 'radar',
      opacity: 0,
      maxZoom: 14,
      maxNativeZoom: frame.source === 'rain' ? 7 : 8,
      attribution: credit
    });
  }
  function sampleUrl(frame) {
    if (frame.image) return frame.image;
    var z = 6;
    var x = 17;
    var y = 26;
    if (map) {
      z = Math.max(4, Math.min(map.getZoom(), 7));
      var point = map.project(map.getCenter(), z).divideBy(256).floor();
      x = point.x;
      y = point.y;
    }
    return tileUrl(frame, z, x, y);
  }
  function keepGoodFrames(list) {
    var queue = list.slice();
    var workers = 0;
    return new Promise(function (resolve) {
      if (!queue.length) { resolve([]); return; }
      function pump() {
        if (!queue.length && workers === 0) {
          var good = list.filter(function (frame) { return frame.ok; });
          resolve(good.length ? good : list.slice());
          return;
        }
        while (workers < 4 && queue.length) {
          workers += 1;
          (function (frame) {
            probeUrl(sampleUrl(frame)).then(function (ok) {
              frame.ok = ok;
              workers -= 1;
              pump();
            });
          })(queue.shift());
        }
      }
      pump();
    });
  }
  function preloadFrames() {
    if (!map || !frames.length) return;
    var z = Math.min(Math.max(map.getZoom(), 4), 8);
    var bounds = map.getBounds().pad(0.2);
    var nw = map.project(bounds.getNorthWest(), z).divideBy(256).floor();
    var se = map.project(bounds.getSouthEast(), z).divideBy(256).floor();
    var coords = [];
    for (var x = nw.x; x <= se.x && coords.length < 12; x++) {
      for (var y = nw.y; y <= se.y && coords.length < 12; y++) coords.push([x, y]);
    }
    frames.forEach(function (frame) {
      coords.forEach(function (c) {
        var img = new Image();
        img.decoding = 'async';
        img.src = tileUrl(frame, z, c[0], c[1]);
      });
    });
  }
  function applyRadar(cache) {
    var wasPlaying = playing;
    var token = ++radarToken;
    var latest = cache.latest;
    var step = 5 * 60 * 1000;
    var built = Array.isArray(cache.scans) && cache.scans.length ? cache.scans.slice() : [];
    if (!built.length) {
      for (var t = latest - 2 * 60 * 60 * 1000; t <= latest; t += step) {
        built.push({ kind: 'obs', time: t, comp: iemStamp(t), ok: true });
      }
    }
    var observedLatest = built.length ? built.reduce(function (max, frame) { return Math.max(max, frame.time); }, 0) : latest;
    var forecastCount = 0;
    if (futureOn && cache.hrrr) {
      var runMs = cache.hrrr.runMs;
      for (var lead = 15; lead <= cache.hrrr.maxLead; lead += 15) {
        var when = runMs + lead * 60 * 1000;
        if (when <= observedLatest) continue;
        if (when > observedLatest + 60 * 60 * 1000) break;
        built.push({
          kind: 'forecast',
          time: when,
          lead: pad4(lead),
          run: cache.hrrr.run,
          comp: '',
          ok: true
        });
        forecastCount += 1;
      }
    }
    keepGoodFrames(built).then(function (good) {
      if (token !== radarToken || !map) return;
      clearLoop();
      frames = good;
      forecastCount = frames.filter(function (frame) { return frame.kind === 'forecast'; }).length;
      frameLayers = frames.map(makeLayer);
      var crt = document.querySelector('.wx-crt');
      radarHasFuture = forecastCount > 0;
      if (crt) crt.classList.toggle('is-past', !radarHasFuture);
      syncLiveUnderlay();
      showLatest().then(function () {
        if (token !== radarToken) return;
        if (wasPlaying || autoplay) play();
        preloadFrames();
      });
      if (radarHasFuture) note('Looping past, now, and the forecast.');
      else note('This source loops past to now.');
    });
  }
  function loadRecentScans() {
    var end = new Date();
    var start = new Date(end.getTime() - 2 * 60 * 60 * 1000);
    function stamp(date) { return date.toISOString().replace(/\.\d{3}Z$/, 'Z'); }
    var url = 'https://iem.weather.im/json/radar?operation=list&radar=USCOMP&product=N0Q&start='
      + encodeURIComponent(stamp(start)) + '&end=' + encodeURIComponent(stamp(end));
    return getJSON(url).then(function (data) {
      return ((data && data.scans) || []).map(function (scan) {
        var ms = Date.parse(scan.ts);
        return { kind: 'obs', time: ms, comp: iemStamp(ms), ok: true };
      }).filter(function (frame) { return Number.isFinite(frame.time); })
      .sort(function (a, b) { return a.time - b.time; });
    });
  }
  function noaaImage(time) {
    return 'https://mapservices.weather.noaa.gov/eventdriven/rest/services/radar/radar_base_reflectivity_time/ImageServer/exportImage'
      + '?bbox=-87.7,24.4,-79.9,31.1&bboxSR=4326&size=780,520&format=png32&transparent=true&f=image&time=' + String(Math.round(time));
  }
  function loadNoaa() {
    return fetch('https://mapservices.weather.noaa.gov/eventdriven/rest/services/radar/radar_base_reflectivity_time/ImageServer?f=json')
      .then(function (res) { if (!res.ok) throw new Error('noaa'); return res.json(); })
      .then(function (meta) {
        var extent = meta.timeInfo && meta.timeInfo.timeExtent;
        if (!extent || extent.length < 2) throw new Error('noaa time');
        var step = 10 * 60 * 1000;
        var built = [];
        for (var t = extent[0]; t <= extent[1]; t += step) {
          built.push({ kind: 'obs', time: t, image: noaaImage(t), ok: true, source: 'noaa' });
        }
        if (built.length && built[built.length - 1].time < extent[1] - 60000) {
          built.push({ kind: 'obs', time: extent[1], image: noaaImage(extent[1]), ok: true, source: 'noaa' });
        }
        return { at: Date.now(), frames: built, hasFuture: false, mode: 'built' };
      });
  }
  function loadRain() {
    return getJSON('https://api.rainviewer.com/public/weather-maps.json')
      .then(function (data) {
        var host = data.host || 'https://tilecache.rainviewer.com';
        var radar = data.radar || {};
        var past = radar.past || [];
        var nowcast = radar.nowcast || [];
        var built = past.map(function (frame) {
          return { kind: 'obs', time: frame.time * 1000, path: frame.path, host: host, source: 'rain', ok: true };
        });
        nowcast.forEach(function (frame) {
          built.push({ kind: 'forecast', time: frame.time * 1000, path: frame.path, host: host, source: 'rain', ok: true });
        });
        if (!built.length) throw new Error('rain empty');
        return { at: Date.now(), frames: built, hasFuture: nowcast.length > 0, mode: 'built' };
      });
  }
  function loadIem() {
    var includeFuture = futureOn;
    var observations = loadRecentScans().catch(function () { return null; }).then(function (scans) {
      function verify(tries) {
        if (scans && scans.length) {
          var last = scans[scans.length - 1];
          return probeUrl(tileUrl(last, 2, 1, 1)).then(function (ok) {
            if (ok) return { scans: scans, latest: last.time };
            scans.pop();
            if (tries < 2 && scans.length) return verify(tries + 1);
            return findLatest().then(function (latest) { return { scans: null, latest: latest }; });
          });
        }
        return findLatest().then(function (latest) { return { scans: scans, latest: latest }; });
      }
      return verify(0);
    });
    return Promise.all([observations, includeFuture ? findHrrr() : Promise.resolve(null)])
      .then(function (pair) {
        var pack = { at: Date.now(), scans: pair[0].scans, latest: pair[0].latest, hrrr: pair[1], mode: 'iem' };
        if (Date.now() - pack.latest <= 30 * 60000) return pack;
        return loadRain().then(function (alt) {
          var observed = alt.frames.filter(function (frame) { return frame.kind !== 'forecast'; })
            .sort(function (a, b) { return a.time - b.time; });
          var last = observed[observed.length - 1];
          if (!last || last.time <= pack.latest) return pack;
          return probeUrl(sampleUrl(last)).then(function (ok) {
            if (!ok) return pack;
            var built = observed.map(function (frame) {
              frame.fallback = true;
              return frame;
            });
            if (includeFuture && pack.hrrr) {
              for (var lead = 15; lead <= pack.hrrr.maxLead; lead += 15) {
                var when = pack.hrrr.runMs + lead * 60000;
                if (when <= last.time) continue;
                if (when > last.time + 60 * 60000) break;
                built.push({ kind: 'forecast', time: when, lead: pad4(lead), run: pack.hrrr.run, comp: '', ok: true });
              }
            } else if (includeFuture) {
              built = built.concat(alt.frames.filter(function (frame) { return frame.kind === 'forecast'; }));
            }
            return {
              at: Date.now(), frames: built, mode: 'built', fallback: true,
              hasFuture: built.some(function (frame) { return frame.kind === 'forecast'; })
            };
          });
        }).catch(function () { return pack; });
      });
  }
  function loadRadar() {
    var key = radarSource + (radarSource === 'iem' && futureOn ? '-future' : '');
    var cached = radarCaches[key];
    if (cached && Date.now() - cached.at < 8 * 60 * 1000) {
      if (cached.mode === 'iem') applyRadar(cached);
      else applyBuilt(cached);
      return;
    }
    if ($('wxStamp')) $('wxStamp').textContent = 'Loading the latest radar…';
    var job = radarSource === 'rain' ? loadRain() : radarSource === 'noaa' ? loadNoaa() : loadIem();
    job.then(function (pack) {
      radarCaches[key] = pack;
      radarCache = pack;
      if (pack.mode === 'iem') applyRadar(pack);
      else applyBuilt(pack);
    }).catch(function () {
      $('wxStamp').textContent = 'Radar loop unavailable';
      note('That radar source did not load. Try another source.');
    });
  }
  function applyBuilt(pack) {
    var wasPlaying = playing;
    var token = ++radarToken;
    keepGoodFrames(pack.frames || []).then(function (good) {
      if (token !== radarToken || !map) return;
      clearLoop();
      frames = good;
      radarHasFuture = !!(pack.hasFuture && frames.some(function (frame) { return frame.kind === 'forecast'; }));
      frameLayers = frames.map(makeLayer);
      var crt = document.querySelector('.wx-crt');
      if (crt) crt.classList.toggle('is-past', !radarHasFuture);
      syncLiveUnderlay();
      showLatest().then(function () {
        if (token !== radarToken) return;
        if (wasPlaying || autoplay) play();
        if (!pack.frames || !pack.frames[0] || !pack.frames[0].image) preloadFrames();
      });
      if (radarHasFuture) note('Looping past, now, and the forecast.');
      else note('This source loops past to now.');
    });
  }
  function play() {
    if (playing || frames.length < 2) return;
    playing = true;
    var playBtn = $('wxPlay');
    if (playBtn) {
      playBtn.setAttribute('aria-pressed', 'true');
      playBtn.setAttribute('aria-label', 'Pause');
      var playPath = playBtn.querySelector('path');
      if (playPath) playPath.setAttribute('d', 'M6 5h4v14H6zm8 0h4v14h-4z');
    }
    function tick() {
      if (!playing) return;
      showFrame(frameIndex + 1).then(function () {
        if (!playing) return;
        playTimer = setTimeout(tick, speedMs);
      });
    }
    showFrame(frameIndex).then(function () {
      if (!playing) return;
      playTimer = setTimeout(tick, speedMs);
    });
  }
  function pause(fromUser) {
    if (fromUser) autoplay = false;
    playing = false;
    if (playTimer) clearTimeout(playTimer);
    playTimer = 0;
    var playBtn = $('wxPlay');
    if (playBtn) {
      playBtn.setAttribute('aria-pressed', 'false');
      playBtn.setAttribute('aria-label', 'Play');
      var playPath = playBtn.querySelector('path');
      if (playPath) playPath.setAttribute('d', 'M8 5v14l11-7z');
    }
  }
  function syncLiveUnderlay() {
    if (!map || !nexradLayer) return;
    var showLive = nexradOn && !rainOn;
    if (showLive && !map.hasLayer(nexradLayer)) nexradLayer.addTo(map);
    if (!showLive && map.hasLayer(nexradLayer)) map.removeLayer(nexradLayer);
  }
  function setRain(on) {
    rainOn = on;
    $('wxRain').checked = on;
    if (!on) frameLayers.forEach(function (layer) { map.removeLayer(layer); });
    else showFrame(frameIndex);
    syncLiveUnderlay();
    save();
  }
  function setNexrad(on) {
    nexradOn = on;
    $('wxNexrad').checked = on;
    syncLiveUnderlay();
    save();
  }
  function loadShips() {
    if (shipLoaded) return Promise.resolve();
    return Promise.all([
      fetch('/cruises/fleet.json').then(function (res) { return res.json(); }),
      fetch('/cruises/positions.json').then(function (res) { return res.json(); })
    ]).then(function (pair) {
      var fleet = (pair[0] && pair[0].ships) || [];
      var rows = (pair[1] && pair[1].ships) || {};
      var names = {};
      fleet.forEach(function (ship) { names[ship.mmsi] = ship.name; });
      var count = 0;
      fleet.forEach(function (ship) {
        var row = rows[ship.mmsi];
        if (!row || typeof row.lat !== 'number' || typeof row.lon !== 'number') return;
        count += 1;
        var marker = L.circleMarker([row.lat, row.lon], {
          radius: 6,
          weight: 2,
          color: '#ffffff',
          fillColor: '#1d4ed8',
          fillOpacity: 1
        });
        var node = document.createElement('div');
        var title = document.createElement('strong');
        title.textContent = ship.name;
        var body = document.createElement('div');
        var bits = [];
        if (row.destination) bits.push('Bound for ' + row.destination);
        if (typeof row.sog === 'number') bits.push(row.sog + ' kn');
        if (row.seen) bits.push('Heard ' + row.seen);
        body.textContent = bits.join(' · ') || 'Last reported position';
        node.appendChild(title);
        node.appendChild(body);
        marker.bindPopup(node, { className: 'ship-callout', maxWidth: 220, autoPanPadding: [16, 16] });
        marker.addTo(shipLayer);
      });
      shipLoaded = true;
      $('wxShips').parentNode.lastChild.textContent = ' Cruise ships (' + count + ')';
    });
  }
  function setShips(on) {
    shipsOn = on;
    $('wxShips').checked = on;
    if (!on) {
      map.removeLayer(shipLayer);
      save();
      return;
    }
    loadShips().then(function () {
      if (shipsOn) shipLayer.addTo(map);
    }).catch(function () {
      note('Ship positions did not load. The radar is still on.');
    });
    save();
  }

  function glanceText(id, value) {
    var node = $(id);
    if (node) node.textContent = value;
  }
  var PORT_LAT = 28.41;
  var PORT_LON = -80.60;
  function kmFromPort(lat, lon) {
    var rad = Math.PI / 180;
    var dLat = (PORT_LAT - lat) * rad;
    var dLon = (PORT_LON - lon) * rad;
    var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat * rad) * Math.cos(PORT_LAT * rad) *
      Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }
  function nearPort() {
    if (placePending) return false;
    return !!(place && isFinite(place.lat) && isFinite(place.lon) && kmFromPort(place.lat, place.lon) <= 100);
  }
  function setTideVisible(show) {
    var tide = $('wxTide');
    if (!tide) return;
    tide.hidden = !show;
    tide.style.display = show ? '' : 'none';
  }
  function loadGlance() {
    var stamp = placeStamp();
    if (!nearPort()) {
      setTideVisible(false);
    } else {
      setTideVisible(true);
      var start = new Intl.DateTimeFormat('en-CA', {
        timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit'
      }).format(new Date()).replace(/-/g, '');
      var tideUrl = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?station=8721604&product=predictions&datum=MLLW&time_zone=lst_ldt&units=english&interval=hilo&format=json&begin_date=' + start + '&range=48';
      (window.MONDO_TIDE ? window.MONDO_TIDE.get(tideUrl) : fetch(tideUrl).then(function (res) { return res.json(); })).then(function (data) {
        if (stalePlace(stamp) || !nearPort()) return;
        var rows = data.predictions || [];
        var next = null;
        var nowParts = new Intl.DateTimeFormat('en-US', {
          timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit',
          hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
        }).formatToParts(new Date());
        var nowMap = {};
        nowParts.forEach(function (part) { nowMap[part.type] = part.value; });
        var nowKey = nowMap.year + '-' + nowMap.month + '-' + nowMap.day + ' ' + nowMap.hour + ':' + nowMap.minute;
        rows.forEach(function (row) {
          var match = String(row.t || '').match(/(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/);
          if (!match) return;
          var key = match[1] + '-' + match[2] + '-' + match[3] + ' ' + match[4] + ':' + match[5];
          if (key < nowKey) return;
          if (!next || key < next.key) next = { key: key, hour: Number(match[4]), minute: match[5], type: row.type, v: Number(row.v) };
        });
        if (!next) throw new Error('empty');
        var kind = next.type === 'H' ? 'High' : 'Low';
        var clock = ((next.hour % 12) || 12) + ':' + next.minute + (next.hour >= 12 ? ' PM' : ' AM');
        glanceText('wxTide', 'Port Canaveral ' + kind.toLowerCase() + ' ' + clock + ', ' + next.v.toFixed(1) + ' ft');
      }).catch(function () {
        if (stalePlace(stamp) || !nearPort()) return;
        glanceText('wxTide', 'Port Canaveral tides');
      });
    }
    var stormUrl = 'https://services9.arcgis.com/RHVPKKiFTONKtxq3/arcgis/rest/services/Active_Hurricanes_v1/FeatureServer/1/query?where=' +
      encodeURIComponent("BASIN='AL'") + '&outFields=STORMNAME,STORMTYPE&returnGeometry=false&f=json';
    fetch(stormUrl).then(function (res) { return res.json(); }).then(function (data) {
      var features = data.features || [];
      var link = $('wxTropics');
      if (!link) return;
      if (!features.length) {
        link.hidden = true;
        return;
      }
      var names = features.map(function (feat) {
        var attr = feat.attributes || {};
        var name = attr.STORMNAME || 'Storm';
        var kind = attr.STORMTYPE || '';
        return kind ? name + ' ' + kind : name;
      });
      link.hidden = false;
      link.textContent = names.join(', ');
    }).catch(function () {
      var link = $('wxTropics');
      if (link) link.hidden = true;
    });
  }
  function loadForecast() {
    var stamp = placeStamp();
    var cond = $('wxCond');
    cond.textContent = 'Tuning the forecast…';
    clearNode($('wxFacts'));
    clearNode($('wxHourly'));
    clearNode($('wxDays'));
    clearNode($('wxAlerts'));
    var meteo = 'https://api.open-meteo.com/v1/forecast?latitude=' + place.lat + '&longitude=' + place.lon +
      '&current=temperature_2m,apparent_temperature,relative_humidity_2m,pressure_msl,wind_speed_10m,wind_direction_10m,uv_index,weather_code' +
      '&hourly=precipitation_probability,temperature_2m,weather_code' +
      '&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max' +
      '&temperature_unit=fahrenheit&wind_speed_unit=mph&timezone=auto&forecast_days=7';
    var temp = $('wxTemp');
    if (temp) {
      temp.textContent = 'Loading';
      temp.classList.add('is-pending');
    }
    var current = fetch(meteo).then(function (res) { return res.json(); }).then(function (data) {
      if (stalePlace(stamp)) return;
      paintMeteo(data);
    }).catch(function () {
      if (stalePlace(stamp)) return;
      cond.textContent = 'The forecast did not load.';
      if (temp) {
        temp.textContent = 'Unavailable';
        temp.classList.remove('is-pending');
      }
      if (!document.getElementById('wxRetry')) {
        var retry = document.createElement('button');
        retry.type = 'button';
        retry.id = 'wxRetry';
        retry.className = 'btn';
        retry.textContent = 'Retry forecast';
        retry.addEventListener('click', loadForecast);
        cond.after(retry);
      }
    });
    var points = 'https://api.weather.gov/points/' + place.lat.toFixed(4) + ',' + place.lon.toFixed(4);
    fetch(points, { headers: { Accept: 'application/geo+json' } }).then(function (res) {
      if (!res.ok) throw new Error('nws');
      return res.json();
    }).then(function (data) {
      if (stalePlace(stamp)) return;
      var props = data.properties || {};
      var rel = props.relativeLocation && props.relativeLocation.properties;
      if (rel && rel.city && !place.keepName && place.id !== 'gps' && place.id !== 'us' && place.id !== 'caribbean' && place.id !== 'cococay') {
        place.name = rel.city + (rel.state ? ', ' + rel.state : '');
        paintPlace();
        if (placeSaved) save();
      }
      if (props.forecast) {
        fetch(props.forecast, { headers: { Accept: 'application/geo+json' } }).then(function (res) { return res.json(); }).then(function (cast) {
          if (stalePlace(stamp)) return;
          var periods = (cast.properties && cast.properties.periods) || [];
          if (periods[0] && periods[0].shortForecast) cond.textContent = periods[0].shortForecast;
        }).catch(function () {});
      }
    }).catch(function () { /* Open-Meteo still covers the numbers */ });
    fetch('https://api.weather.gov/alerts/active?point=' + place.lat.toFixed(4) + ',' + place.lon.toFixed(4), {
      headers: { Accept: 'application/geo+json' }
    }).then(function (res) { return res.json(); }).then(function (data) {
      if (stalePlace(stamp)) return;
      paintAlerts(data);
    }).catch(function () {
      if (stalePlace(stamp)) return;
      paintAlerts(null);
    });
    return current;
  }
  function paintMeteo(data) {
    var cur = data.current || {};
    var tempNode = $('wxTemp');
    if (tempNode) tempNode.classList.remove('is-pending');
    if (typeof cur.temperature_2m === 'number') tempNode.textContent = Math.round(cur.temperature_2m) + '°';
    else if (tempNode) tempNode.textContent = 'No temperature in this feed';
    var facts = $('wxFacts');
    clearNode(facts);
    if (typeof cur.apparent_temperature === 'number') facts.appendChild(fact('Feels like', Math.round(cur.apparent_temperature) + '°'));
    if (typeof cur.relative_humidity_2m === 'number') facts.appendChild(fact('Humidity', Math.round(cur.relative_humidity_2m) + '%'));
    if (typeof cur.wind_speed_10m === 'number') facts.appendChild(fact('Wind', Math.round(cur.wind_speed_10m) + ' mph ' + compass(cur.wind_direction_10m)));
    if (typeof cur.uv_index === 'number') facts.appendChild(fact('UV', cur.uv_index.toFixed(1)));
    if (typeof cur.pressure_msl === 'number') facts.appendChild(fact('Barometer', (cur.pressure_msl * 0.02953).toFixed(2) + ' in'));
    if ($('wxCond').textContent.indexOf('Tuning') === 0 || $('wxCond').textContent.indexOf('Open-Meteo') === 0) {
      $('wxCond').textContent = sky(cur.weather_code);
    }
    var times = (data.hourly && data.hourly.time) || [];
    function hourKey(iso) {
      var match = /^(\d{4}-\d{2}-\d{2})[T ](\d{2})/.exec(String(iso || ''));
      return match ? match[1] + match[2] : '';
    }
    var nowKey = hourKey(cur.time);
    if (!nowKey && typeof data.utc_offset_seconds === 'number') {
      var shifted = new Date(Date.now() + data.utc_offset_seconds * 1000);
      nowKey = shifted.getUTCFullYear() + '-' + pad2(shifted.getUTCMonth() + 1) + '-' + pad2(shifted.getUTCDate()) + pad2(shifted.getUTCHours());
    }
    var start = 0;
    for (var h = 0; h < times.length; h++) {
      var key = hourKey(times[h]);
      if (key && nowKey && key >= nowKey) { start = h; break; }
    }
    var hourly = $('wxHourly');
    clearNode(hourly);
    for (var i = start; i < Math.min(times.length, start + 8); i++) {
      var cell = document.createElement('div');
      cell.className = 'wx-hour';
      var bar = document.createElement('div');
      bar.className = 'bar';
      var fill = document.createElement('span');
      var pop = data.hourly.precipitation_probability[i];
      var pct = typeof pop === 'number' ? pop : 0;
      fill.style.height = Math.max(4, pct) + '%';
      bar.appendChild(fill);
      var hour = document.createElement('div');
      var clock = String(times[i] || '');
      var hm = /(\d{2}):(\d{2})/.exec(clock);
      var hourNum = hm ? Number(hm[1]) : 0;
      hour.textContent = hm ? ((hourNum % 12) || 12) + (hourNum >= 12 ? 'p' : 'a') : '';
      var chance = document.createElement('div');
      chance.textContent = (typeof pop === 'number' ? pop : '—') + '%';
      var temp = document.createElement('div');
      var reading = data.hourly.temperature_2m && data.hourly.temperature_2m[i];
      temp.textContent = typeof reading === 'number' ? Math.round(reading) + '°' : '';
      cell.appendChild(bar);
      cell.appendChild(hour);
      cell.appendChild(temp);
      cell.appendChild(chance);
      hourly.appendChild(cell);
    }
    if (data.daily) paintDaily(data.daily);
  }
  function paintDaily(daily) {
    var box = $('wxDays');
    clearNode(box);
    (daily.time || []).forEach(function (day, i) {
      var card = document.createElement('article');
      card.className = 'wx-day';
      var name = document.createElement('b');
      name.textContent = new Date(day + 'T12:00:00').toLocaleDateString('en-US', { weekday: 'short' });
      var hi = document.createElement('div');
      hi.className = 'hi';
      hi.textContent = Math.round(daily.temperature_2m_max[i]) + '°/' + Math.round(daily.temperature_2m_min[i]) + '°';
      var skyText = document.createElement('div');
      skyText.textContent = sky(daily.weather_code[i]);
      var pop = document.createElement('div');
      pop.textContent = (daily.precipitation_probability_max[i] != null ? daily.precipitation_probability_max[i] : '—') + '%';
      card.appendChild(name);
      card.appendChild(hi);
      card.appendChild(skyText);
      card.appendChild(pop);
      box.appendChild(card);
    });
  }
  function paintAlerts(data) {
    var box = $('wxAlerts');
    clearNode(box);
    var features = (data && data.features) || [];
    if (!features.length) {
      var clear = document.createElement('div');
      clear.className = 'wx-alert is-clear';
      clear.textContent = 'No active NWS advisories for this point.';
      box.appendChild(clear);
      return;
    }
    features.slice(0, 4).forEach(function (feature) {
      var props = feature.properties || {};
      var card = document.createElement('div');
      var eventName = props.event || 'Advisory';
      var lower = eventName.toLowerCase();
      card.className = 'wx-alert ' + (lower.indexOf('warning') >= 0 ? 'is-warning' : lower.indexOf('watch') >= 0 ? 'is-watch' : 'is-advisory');
      var title = document.createElement('strong');
      title.textContent = eventName;
      var headline = document.createElement('div');
      var until = props.ends || props.expires;
      var untilText = '';
      if (until) {
        var end = new Date(until);
        if (isFinite(end.getTime())) {
          untilText = 'until ' + end.toLocaleString('en-US', {
            timeZone: 'America/New_York',
            weekday: 'short',
            hour: 'numeric'
          });
        }
      }
      headline.textContent = untilText ? ' · ' + untilText : '';
      card.appendChild(title);
      card.appendChild(headline);
      box.appendChild(card);
    });
  }
  function seaCard(title, current) {
    var card = document.createElement('div');
    card.className = 'wx-sea';
    var name = document.createElement('b');
    name.textContent = title;
    var body = document.createElement('div');
    if (!current || current.wave_height == null) {
      body.textContent = 'No wave report for this point.';
    } else {
      var sst = current.sea_surface_temperature;
      var water = '';
      if (typeof sst === 'number') water = ' Water ' + Math.round(sst < 45 ? sst * 9 / 5 + 32 : sst) + '°.';
      body.textContent = 'Waves ' + current.wave_height.toFixed(1) + ' ft · ' +
        (current.wave_period != null ? current.wave_period.toFixed(0) + ' sec ' : '') +
        compass(current.wave_direction) + '.' + water;
    }
    card.appendChild(name);
    card.appendChild(body);
    return card;
  }
  function marineUrl(lat, lon) {
    return 'https://marine-api.open-meteo.com/v1/marine?latitude=' + lat + '&longitude=' + lon +
      '&current=wave_height,wave_direction,wave_period,sea_surface_temperature&length_unit=imperial&timezone=auto';
  }
  function loadMarine() {
    var stamp = placeStamp();
    var localName = place.name;
    var box = $('wxMarine');
    clearNode(box);
    var jobs = [fetch(marineUrl(PORT.lat, PORT.lon)).then(function (res) { return res.json(); }).then(function (data) {
      if (stalePlace(stamp)) return;
      box.appendChild(seaCard('Port Canaveral', data.current));
    }).catch(function () {
      if (stalePlace(stamp)) return;
      box.appendChild(seaCard('Port Canaveral', null));
    })];
    if (miles(place.lat, place.lon, PORT.lat, PORT.lon) > 25) {
      jobs.push(fetch(marineUrl(place.lat, place.lon)).then(function (res) { return res.json(); }).then(function (data) {
        if (stalePlace(stamp)) return;
        box.appendChild(seaCard('Seas near ' + localName, data.current));
      }).catch(function () {}));
    }
    return Promise.all(jobs);
  }

  function chord() {
    if (!music.on || !music.ctx) return;
    if (window.MONDO_AUDIO && window.MONDO_AUDIO.muted()) {
      stopMusic();
      note('The tray mute is on. Unmute, then press the music button again.');
      return;
    }
    var ctx = music.ctx;
    var now = ctx.currentTime;
    var notes = CHORDS[music.step % CHORDS.length];
    music.step += 1;
    notes.forEach(function (freq, i) {
      var osc = ctx.createOscillator();
      var gain = ctx.createGain();
      osc.type = i === 0 ? 'sine' : 'triangle';
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.exponentialRampToValueAtTime(0.028, now + 0.06);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 1.7);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 1.85);
    });
  }
  function startMusic() {
    if (window.MONDO_AUDIO && window.MONDO_AUDIO.muted()) {
      note('The tray mute is on. Unmute, then press the music button again.');
      return;
    }
    var Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    if (!music.ctx) music.ctx = new Ctx();
    music.ctx.resume();
    if (music.on) return;
    music.on = true;
    $('wxMusic').setAttribute('aria-pressed', 'true');
    chord();
    music.timer = setInterval(chord, 2000);
  }
  function stopMusic() {
    music.on = false;
    if (music.timer) clearInterval(music.timer);
    music.timer = 0;
    var btn = $('wxMusic');
    if (btn) btn.setAttribute('aria-pressed', 'false');
  }

  function boot() {
    var year = $('yr');
    if (year) year.textContent = String(new Date().getFullYear());
    var needIp = seedPlace();
    buildPresets();
    $('wxOpacity').value = String(Math.round(opacity * 100));
    $('wxSpeed').value = String(speedMs);
    $('wxPast').setAttribute('aria-pressed', futureOn ? 'false' : 'true');
    $('wxFuture').setAttribute('aria-pressed', futureOn ? 'true' : 'false');
    $('wxRain').checked = rainOn;
    $('wxNexrad').checked = nexradOn;
    $('wxShips').checked = shipsOn;
    paintPlace();
    if (typeof L === 'undefined') {
      note('The map library did not load.');
      return;
    }
    initMap();
    if (shipsOn) setShips(true);
    loadRadar();
    loadForecast();
    loadMarine();
    loadGlance();
    $('wxSearch').addEventListener('submit', function (event) {
      event.preventDefault();
      var q = $('wxQuery').value.replace(/\s+/g, ' ').trim();
      if (!q) return;
      note('Looking up ' + q + '…');
      var seq = ++searchSeq;
      geocode(q).then(function (hit) {
        if (seq !== searchSeq) return;
        if (!hit) {
          note('No match for that ZIP or city.');
          return;
        }
        applyPlace({
          id: '',
          q: q,
          name: hit.name + (hit.admin1 ? ', ' + hit.admin1 : ''),
          lat: hit.latitude,
          lon: hit.longitude,
          zoom: /^\d{5}$/.test(q) ? 10 : 9
        });
        note('Centered on ' + place.name + '.');
      }).catch(function () {
        if (seq !== searchSeq) return;
        note('The place lookup did not answer.');
      });
    });
    $('wxPlay').addEventListener('click', function () { if (playing) pause(true); else { autoplay = true; play(); } });
    $('wxSource').addEventListener('change', function (event) {
      radarSource = event.target.value || 'iem';
      var horizon = $('wxHorizon');
      if (horizon) horizon.hidden = radarSource !== 'iem';
      loadRadar();
    });
    $('wxPrev').addEventListener('click', function () { pause(); showFrame(frameIndex - 1); });
    $('wxNext').addEventListener('click', function () { pause(); showFrame(frameIndex + 1); });
    $('wxScrub').addEventListener('input', function (event) {
      pause();
      showFrame(Number(event.target.value));
    });
    $('wxOpacity').addEventListener('input', function (event) {
      opacity = Number(event.target.value) / 100;
      frameLayers.forEach(function (layer) { layer.setOpacity(opacity); });
      if (nexradLayer) nexradLayer.setOpacity(opacity);
      save();
    });
    $('wxSpeed').addEventListener('change', function (event) {
      speedMs = Number(event.target.value) || 700;
      if (playing) { pause(); play(); }
      save();
    });
    function setHorizon(on) {
      futureOn = on;
      $('wxPast').setAttribute('aria-pressed', on ? 'false' : 'true');
      $('wxFuture').setAttribute('aria-pressed', on ? 'true' : 'false');
      save();
      if (radarCache && radarCache.mode === 'built') loadRadar();
      else if (radarCache) applyRadar(radarCache);
      else loadRadar();
    }
    $('wxPast').addEventListener('click', function () { setHorizon(false); });
    $('wxFuture').addEventListener('click', function () { setHorizon(true); });
    $('wxRain').addEventListener('change', function (event) { setRain(event.target.checked); });
    $('wxNexrad').addEventListener('change', function (event) { setNexrad(event.target.checked); });
    $('wxShips').addEventListener('change', function (event) { setShips(event.target.checked); });
    $('wxMusic').addEventListener('click', function () {
      if (music.on) stopMusic();
      else startMusic();
    });
    document.addEventListener('mondo-audio', function (event) {
      if (event.detail && event.detail.muted) stopMusic();
    });
    setInterval(loadRadar, 8 * 60 * 1000);
    setInterval(function () { if (!document.hidden) paintChrome(); }, 60000);
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) return;
      paintChrome();
      if (map && radarCache && Date.now() - radarCache.at >= 8 * 60 * 1000) loadRadar();
    });
    if (needIp) lookupAndApply();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
