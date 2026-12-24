/* Tonight's sky: sunset, the moon, and a bright pass of the space station. */
(function () {
  'use strict';
  var PLACE_KEY = 'mondosupreme.place.v1';
  var LAT = null;
  var LON = null;
  var PLACE = '';
  var TZ = 'UTC';
  var MU = 398600.4418;
  var RE = 6378.137;
  var J2 = 1.08262668e-3;
  var E2 = 0.00669437999014;

  function clock(ms) {
    return new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, hour: 'numeric', minute: '2-digit'
    }).format(new Date(ms));
  }
  function etMs(text) {
    var m = String(text || '').match(/(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
    if (!m) return 0;
    var utc = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]));
    var map = {};
    new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit'
    }).formatToParts(utc).forEach(function (part) { map[part.type] = part.value; });
    var hour = map.hour === '24' ? 0 : Number(map.hour);
    var wall = Date.UTC(+map.year, +map.month - 1, +map.day, hour, +map.minute);
    return utc.getTime() - (wall - utc.getTime());
  }
  function etDate(date) {
    var parts = new Intl.DateTimeFormat('en-CA', {
      timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit'
    }).format(date);
    return parts;
  }
  function gmst(ms) {
    var JD = ms / 86400000 + 2440587.5;
    var T = (JD - 2451545.0) / 36525;
    var g = 280.46061837 + 360.98564736629 * (JD - 2451545.0) + 0.000387933 * T * T - T * T * T / 38710000;
    g = ((g % 360) + 360) % 360;
    return g * Math.PI / 180;
  }
  function parseTLE(l1, l2) {
    var year = Number(l1.slice(18, 20));
    var full = year < 57 ? 2000 + year : 1900 + year;
    var day = Number(l1.slice(20, 32));
    return {
      epochMs: Date.UTC(full, 0, 1) + (day - 1) * 86400000,
      inc: Number(l2.slice(8, 16)) * Math.PI / 180,
      raan: Number(l2.slice(17, 25)) * Math.PI / 180,
      ecc: Number('0.' + l2.slice(26, 33).trim()),
      argp: Number(l2.slice(34, 42)) * Math.PI / 180,
      ma: Number(l2.slice(43, 51)) * Math.PI / 180,
      n: Number(l2.slice(52, 63)) * 2 * Math.PI / 86400
    };
  }
  function propagate(el, ms) {
    var dt = (ms - el.epochMs) / 1000;
    var a = Math.cbrt(MU / (el.n * el.n));
    var p = a * (1 - el.ecc * el.ecc);
    var cosI = Math.cos(el.inc);
    var factor = 1.5 * el.n * J2 * Math.pow(RE / p, 2);
    var raan = el.raan + (-factor * cosI) * dt;
    var argp = el.argp + (0.5 * factor * (5 * cosI * cosI - 1)) * dt;
    var nM = el.n + 0.5 * factor * Math.sqrt(1 - el.ecc * el.ecc) * (3 * cosI * cosI - 1);
    var M = el.ma + nM * dt;
    M = ((M % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
    var E = M;
    var i;
    for (i = 0; i < 15; i++) E -= (E - el.ecc * Math.sin(E) - M) / (1 - el.ecc * Math.cos(E));
    var r = a * (1 - el.ecc * Math.cos(E));
    var nu = Math.atan2(Math.sqrt(1 - el.ecc * el.ecc) * Math.sin(E), Math.cos(E) - el.ecc);
    var u = argp + nu;
    var cu = Math.cos(u);
    var su = Math.sin(u);
    var co = Math.cos(raan);
    var so = Math.sin(raan);
    var ci = Math.cos(el.inc);
    var si = Math.sin(el.inc);
    var x = r * (co * cu - so * su * ci);
    var y = r * (so * cu + co * su * ci);
    var z = r * su * si;
    var g = gmst(ms);
    return {
      x: x * Math.cos(g) + y * Math.sin(g),
      y: -x * Math.sin(g) + y * Math.cos(g),
      z: z
    };
  }
  function sunUnit(ms) {
    var JD = ms / 86400000 + 2440587.5;
    var n = JD - 2451545.0;
    var L = (280.460 + 0.9856474 * n) * Math.PI / 180;
    var g = (357.528 + 0.9856003 * n) * Math.PI / 180;
    var lambda = L + (1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * Math.PI / 180;
    var eps = 23.439 * Math.PI / 180;
    var x = Math.cos(lambda);
    var y = Math.cos(eps) * Math.sin(lambda);
    var z = Math.sin(eps) * Math.sin(lambda);
    var th = gmst(ms);
    var xe = x * Math.cos(th) + y * Math.sin(th);
    var ye = -x * Math.sin(th) + y * Math.cos(th);
    var m = Math.hypot(xe, ye, z);
    return { x: xe / m, y: ye / m, z: z / m };
  }
  function sunlit(pos, ms) {
    var s = sunUnit(ms);
    var dot = pos.x * s.x + pos.y * s.y + pos.z * s.z;
    if (dot >= 0) return true;
    var px = pos.x - dot * s.x;
    var py = pos.y - dot * s.y;
    var pz = pos.z - dot * s.z;
    return Math.hypot(px, py, pz) > RE;
  }
  function observer() {
    var lat = LAT * Math.PI / 180;
    var lon = LON * Math.PI / 180;
    var sl = Math.sin(lat);
    var cl = Math.cos(lat);
    var N = RE / Math.sqrt(1 - E2 * sl * sl);
    var h = 0.01;
    return {
      lat: lat,
      lon: lon,
      x: (N + h) * cl * Math.cos(lon),
      y: (N + h) * cl * Math.sin(lon),
      z: (N * (1 - E2) + h) * sl
    };
  }
  function look(obs, pos) {
    var dx = pos.x - obs.x;
    var dy = pos.y - obs.y;
    var dz = pos.z - obs.z;
    var east = -Math.sin(obs.lon) * dx + Math.cos(obs.lon) * dy;
    var north = -Math.sin(obs.lat) * Math.cos(obs.lon) * dx - Math.sin(obs.lat) * Math.sin(obs.lon) * dy + Math.cos(obs.lat) * dz;
    var up = Math.cos(obs.lat) * Math.cos(obs.lon) * dx + Math.cos(obs.lat) * Math.sin(obs.lon) * dy + Math.sin(obs.lat) * dz;
    return {
      el: Math.atan2(up, Math.hypot(east, north)) * 180 / Math.PI,
      az: (Math.atan2(east, north) * 180 / Math.PI + 360) % 360
    };
  }
  function compass(deg) {
    var names = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
    return names[Math.round((((deg % 360) + 360) % 360) / 45) % 8];
  }
  function passes(el, start, end) {
    var obs = observer();
    var step = 20000;
    var found = [];
    var open = null;
    var t;
    for (t = start; t <= end; t += step) {
      var pos = propagate(el, t);
      var view = look(obs, pos);
      if (view.el >= 10) {
        var lit = sunlit(pos, t);
        if (!open) open = { start: t, peak: t, end: t, maxEl: view.el, az: view.az, rise: view.az, lit: lit ? 1 : 0 };
        else {
          open.end = t;
          if (lit) open.lit += 1;
          if (view.el > open.maxEl) {
            open.maxEl = view.el;
            open.peak = t;
            open.az = view.az;
          }
        }
      } else if (open) {
        found.push(open);
        open = null;
      }
    }
    if (open) found.push(open);
    return found.filter(function (pass) { return pass.end - pass.start >= 40000; });
  }
  function moonName(deg) {
    var d = ((deg % 360) + 360) % 360;
    if (d < 22.5 || d >= 337.5) return 'New moon';
    if (d < 67.5) return 'Waxing crescent';
    if (d < 112.5) return 'First quarter';
    if (d < 157.5) return 'Waxing gibbous';
    if (d < 202.5) return 'Full moon';
    if (d < 247.5) return 'Waning gibbous';
    if (d < 292.5) return 'Last quarter';
    return 'Waning crescent';
  }
  function moonLit(deg) {
    var rad = ((deg % 360) + 360) % 360 * Math.PI / 180;
    return Math.round((1 - Math.cos(rad)) / 2 * 100);
  }
  function pickTime(node) {
    if (!node || !node.time) return 0;
    var ms = new Date(node.time).getTime();
    return isNaN(ms) ? 0 : ms;
  }
  function readPlace() {
    try {
      var saved = JSON.parse(localStorage.getItem(PLACE_KEY) || 'null');
      if (!saved || typeof saved !== 'object') return null;
      var lat = Number(saved.lat);
      var lon = Number(saved.lon);
      var name = String(saved.name || '').trim();
      if (!isFinite(lat) || !isFinite(lon)) return null;
      return { name: name || 'your location', lat: lat, lon: lon };
    } catch (e) { return null; }
  }
  function offsetStamp(seconds) {
    var n = Number(seconds);
    if (!isFinite(n)) n = 0;
    var sign = n < 0 ? '-' : '+';
    var abs = Math.abs(n);
    var hh = String(Math.floor(abs / 3600));
    var mm = String(Math.floor((abs % 3600) / 60));
    if (hh.length < 2) hh = '0' + hh;
    if (mm.length < 2) mm = '0' + mm;
    return sign + hh + ':' + mm;
  }
  function applyPlace() {
    var spot = readPlace();
    if (!spot) return null;
    LAT = spot.lat;
    LON = spot.lon;
    PLACE = spot.name;
    return spot;
  }
  function freshClock() {
    return new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York', hour: 'numeric', minute: '2-digit'
    }).format(new Date());
  }
  function setFresh(text, busy) {
    var fresh = document.getElementById('skyFresh');
    if (!fresh) return null;
    if (busy) fresh.setAttribute('aria-busy', 'true');
    else fresh.removeAttribute('aria-busy');
    fresh.textContent = text;
    return fresh;
  }
  function load() {
    var spot = applyPlace();
    if (!spot) return Promise.reject(new Error('place'));
    var meteo = 'https://api.open-meteo.com/v1/forecast?latitude=' + LAT + '&longitude=' + LON +
      '&daily=sunrise,sunset&forecast_days=2&timezone=auto';
    return fetch(meteo).then(function (res) { if (!res.ok) throw new Error('sun'); return res.json(); }).then(function (forecast) {
      if (forecast.timezone) TZ = forecast.timezone;
      var moonUrl = 'https://api.met.no/weatherapi/sunrise/3.0/moon?lat=' + LAT + '&lon=' + LON +
        '&date=' + etDate(new Date()) + '&offset=' + encodeURIComponent(offsetStamp(forecast.utc_offset_seconds));
      return Promise.all([
        Promise.resolve(forecast),
        fetch(moonUrl).then(function (res) { if (!res.ok) throw new Error('moon'); return res.json(); }).catch(function () { return {}; }),
        fetch('https://api.wheretheiss.at/v1/satellites/25544/tles').then(function (res) { if (!res.ok) throw new Error('tle'); return res.json(); })
      ]);
    }).then(function (parts) {
      var daily = parts[0].daily || {};
      var props = parts[1].properties || {};
      var now = Date.now();
      var set0 = etMs(daily.sunset[0]);
      var rise0 = etMs(daily.sunrise[0]);
      var rise1 = daily.sunrise[1] ? etMs(daily.sunrise[1]) : rise0 + 86400000;
      var set1 = daily.sunset[1] ? etMs(daily.sunset[1]) : set0 + 86400000;
      var start = set0;
      var end = rise1;
      if (now < rise0) {
        start = now;
        end = rise0;
      } else if (now < set0) {
        start = set0;
        end = rise1;
      } else if (now < rise1) {
        start = now;
        end = rise1;
      } else {
        start = set1;
        end = rise1 + 86400000;
      }
      var el = parseTLE(parts[2].line1, parts[2].line2);
      var list = passes(el, start, end);
      var next = null;
      var dim = null;
      list.forEach(function (pass) {
        if (pass.end < now) return;
        if (pass.lit > 0) {
          if (!next || pass.start < next.start) next = pass;
        } else if (!dim || pass.maxEl > dim.maxEl) dim = pass;
      });
      var phase = props && typeof props.moonphase === 'number' ? props.moonphase : null;
      var name = phase == null ? '' : moonName(phase);
      var high = pickTime(props.high_moon);
      var rise = pickTime(props.moonrise);
      var set = pickTime(props.moonset);
      var line;
      if (next) line = 'ISS ' + clock(next.peak);
      else if (dim) line = 'No bright pass · shadow ' + clock(dim.peak);
      else if (name) line = 'No bright ISS pass · ' + name.toLowerCase();
      else line = 'No bright ISS pass';
      return {
        line: line,
        sunset: set0,
        sunrise: now < rise0 ? rise0 : rise1,
        moon: name,
        lit: phase == null ? null : moonLit(phase),
        moonrise: rise,
        moonset: set,
        high: high,
        highEl: props.high_moon && props.high_moon.disc_centre_elevation,
        pass: next,
        dim: dim,
        passes: list
      };
    });
  }
  function stat(label, value) {
    var node = document.createElement('div');
    node.className = 'today-stat';
    var k = document.createElement('span');
    k.className = 'today-stat-label';
    k.textContent = label;
    var v = document.createElement('strong');
    v.className = 'today-stat-value';
    v.textContent = value;
    node.appendChild(k);
    node.appendChild(v);
    return node;
  }
  function paint(sky) {
    var title = document.getElementById('skyTitle');
    var why = document.getElementById('skyWhy');
    var tape = document.getElementById('skyTape');
    var passBox = document.getElementById('skyPass');
    if (!title) return;
    var kicker = document.getElementById('skyPlace');
    if (kicker) kicker.textContent = PLACE ? 'Tonight over ' + PLACE : "Tonight's sky";
    title.textContent = sky.pass ? 'ISS at ' + clock(sky.pass.peak) : 'No bright ISS pass';
    if (why) {
      if (sky.pass) {
        why.textContent = 'From the ' + compass(sky.pass.rise) + ', up to ' + Math.round(sky.pass.maxEl) + '°. ' +
          clock(sky.pass.start) + ' to ' + clock(sky.pass.end) + '.';
      } else if (sky.dim) {
        why.textContent = 'It crosses ' + Math.round(sky.dim.maxEl) + '° up around ' + clock(sky.dim.peak) + ', but it is in Earth\'s shadow, so it will not shine.';
      } else {
        why.textContent = 'The station does not make a bright pass here before sunrise.';
      }
    }
    if (tape) {
      tape.hidden = false;
      tape.replaceChildren(
        stat('Sunset', clock(sky.sunset)),
        stat('Sunrise', clock(sky.sunrise)),
        stat('Moon', sky.moon || '—'),
        stat('Lit', sky.lit == null ? '—' : sky.lit + '%')
      );
    }
    if (passBox) {
      var bits = [];
      if (sky.moonrise) bits.push('Moonrise ' + clock(sky.moonrise));
      if (sky.moonset) bits.push('Moonset ' + clock(sky.moonset));
      if (sky.high && sky.highEl != null) bits.push('Highest ' + clock(sky.high) + ' · ' + Math.round(sky.highEl) + '°');
      passBox.textContent = bits.join(' · ');
    }
    setFresh('Updated ' + freshClock(), false);
  }
  function boot() {
    if (!document.getElementById('skyTitle')) return;
    var year = document.getElementById('yr');
    if (year) year.textContent = String(new Date().getFullYear());
    var kicker = document.getElementById('skyPlace');
    var spot = applyPlace();
    if (kicker) kicker.textContent = spot ? 'Tonight over ' + spot.name : "Tonight's sky";
    if (!spot) {
      var whyMissing = document.getElementById('skyWhy');
      if (whyMissing) whyMissing.textContent = 'Set your location on the home screen to see tonight’s sky.';
      setFresh('Set your location on the home screen.', false);
      return;
    }
    setFresh('Loading the night…', true);
    load().then(paint).catch(function () {
      var why = document.getElementById('skyWhy');
      if (why) why.textContent = 'The sky did not load.';
      var fresh = setFresh('The sky did not load.', false);
      if (fresh) {
        var retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'btn';
        retry.textContent = 'Retry';
        retry.addEventListener('click', boot);
        fresh.appendChild(retry);
      }
    });
  }
  window.MONDO_SKY = { load: load };
  boot();
})();
