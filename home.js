/* Home facts: greeting, visitor weather, next launch, ships, top stock, tides, tropics. */
(function () {
  'use strict';
  var TZ = 'America/New_York';
  var LAUNCH_API = 'https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=8';
  var PLACE_KEY = 'mondosupreme.place.v1';
  var place = null;

  function $(id) { return document.getElementById(id); }
  var TODAY_KEY = 'mondosupreme.today.v1';
  function readToday() {
    try {
      var bag = JSON.parse(localStorage.getItem(TODAY_KEY) || '{}');
      return bag && typeof bag === 'object' ? bag : {};
    } catch (e) { return {}; }
  }
  function rememberLine(id, value) {
    if (!id || value == null) return;
    var bag = readToday();
    bag[id] = String(value);
    try { localStorage.setItem(TODAY_KEY, JSON.stringify(bag)); } catch (e) {}
  }
  function text(id, value, state) {
    var node = $(id);
    if (!node) return;
    if (state === 'feed-pending' && node.getAttribute('data-saved') === '1') return;
    node.replaceChildren(document.createTextNode(value));
    node.classList.remove('feed-pending', 'feed-error', 'feed-empty');
    if (state) node.classList.add(state);
    if (state === 'feed-pending' || state === 'feed-error') node.removeAttribute('data-saved');
    else {
      node.setAttribute('data-saved', '1');
      rememberLine(id, value);
    }
    var host = node.closest('a, .home-brief-row');
    if (host) host.setAttribute('aria-busy', state === 'feed-pending' ? 'true' : 'false');
  }
  function paintSaved() {
    var bag = readToday();
    ['homeTide', 'homeLaunchLine', 'homeRecipeLine', 'homeShipLine', 'homeStockLine', 'homeTropics'].forEach(function (id) {
      if (bag[id]) text(id, bag[id]);
    });
  }
  function fail(id, message, again) {
    var node = $(id);
    if (!node) return;
    node.classList.remove('feed-pending', 'feed-empty');
    node.classList.add('feed-error');
    node.replaceChildren(document.createTextNode(message + ' '));
    var retry = document.createElement('button');
    retry.type = 'button';
    retry.className = 'feed-retry';
    retry.textContent = 'Retry';
    retry.addEventListener('click', function (event) {
      event.preventDefault();
      event.stopPropagation();
      again();
    });
    node.appendChild(retry);
    var host = node.closest('a, .home-brief-row');
    if (host) host.setAttribute('aria-busy', 'false');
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
  function greet() {
    if (typeof homeHello === 'function') text('homeGreet', homeHello());
    paintPlace();
  }
  function dateLine() {
    return new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, weekday: 'long', month: 'long', day: 'numeric'
    }).format(new Date());
  }
  function readPlace() {
    try {
      var saved = JSON.parse(localStorage.getItem(PLACE_KEY) || 'null');
      if (!saved || typeof saved !== 'object') return null;
      var lat = Number(saved.lat);
      var lon = Number(saved.lon);
      var name = String(saved.name || '').trim();
      if (!name || !isFinite(lat) || !isFinite(lon)) return null;
      return { name: name, lat: lat, lon: lon, source: saved.source || 'cache' };
    } catch (e) { return null; }
  }
  function savePlace(next) {
    place = next;
    try { localStorage.setItem(PLACE_KEY, JSON.stringify(next)); } catch (e) {}
    paintPlace();
  }
  function paintPlace() {
    var node = $('homePlace');
    if (!node) return;
    if (place && place.name) node.textContent = dateLine() + ' · ' + place.name;
    else node.textContent = dateLine() + ' · Set your location';
  }
  function setPlaceStatus(message) {
    var node = $('homePlaceStatus');
    if (!node) return;
    if (message) {
      node.hidden = false;
      node.textContent = message;
    } else {
      node.hidden = true;
      node.textContent = '';
    }
  }
  function setBusy(id, busy) {
    var node = $(id);
    if (!node) return;
    var host = node.closest('a, .home-brief-row') || node;
    host.setAttribute('aria-busy', busy ? 'true' : 'false');
  }
  function needPlace(id) {
    text(id, 'Set your location', 'feed-empty');
    setBusy(id, false);
  }
  function lookupIp() {
    return getJSON('https://ipwho.is/').then(function (data) {
      if (!data || data.success === false) throw new Error('ip');
      var lat = Number(data.latitude);
      var lon = Number(data.longitude);
      var name = String(data.city || data.region || data.country || '').trim();
      if (!name || !isFinite(lat) || !isFinite(lon)) throw new Error('ip');
      return { name: name, lat: lat, lon: lon, source: 'ip' };
    });
  }
  function reverseName(lat, lon) {
    var url = 'https://api-bdc.io/data/reverse-geocode-client?latitude=' +
      encodeURIComponent(lat) + '&longitude=' + encodeURIComponent(lon) + '&localityLanguage=en';
    return getJSON(url).then(function (data) {
      var name = String((data && (data.city || data.locality || data.principalSubdivision)) || '').trim();
      if (!name) throw new Error('name');
      return name;
    });
  }
  function locateFromDevice() {
    return new Promise(function (resolve, reject) {
      if (!navigator.geolocation || typeof navigator.geolocation.getCurrentPosition !== 'function') {
        reject(new Error('geo'));
        return;
      }
      navigator.geolocation.getCurrentPosition(function (pos) {
        var lat = pos && pos.coords && pos.coords.latitude;
        var lon = pos && pos.coords && pos.coords.longitude;
        if (!isFinite(lat) || !isFinite(lon)) { reject(new Error('geo')); return; }
        setPlaceStatus('');
        savePlace({ name: 'Your location', lat: lat, lon: lon, source: 'device' });
        refreshLocalStats();
        reverseName(lat, lon).then(function (name) {
          savePlace({ name: name, lat: lat, lon: lon, source: 'device' });
          setPlaceStatus('');
          resolve(place);
        }, function () {
          setPlaceStatus("Couldn't find a place name, showing weather for your location");
          resolve(place);
        });
      }, function () { reject(new Error('denied')); }, { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 });
    });
  }
  function loadPlace() {
    var cached = readPlace();
    if (cached) {
      place = cached;
      paintPlace();
      return Promise.resolve(place);
    }
    paintPlace();
    return lookupIp().then(function (found) {
      savePlace(found);
      return place;
    }, function () {
      place = null;
      paintPlace();
      fail('homeLine', 'Set your location.', function () {
        loadPlace().then(function () { refreshLocalStats(); });
      });
      needPlace('homeSun');
      needPlace('homeAir');
      needPlace('homeSkyLine');
      setCoastRows(false);
      return null;
    });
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
    return !!(place && isFinite(place.lat) && isFinite(place.lon) && kmFromPort(place.lat, place.lon) <= 100);
  }
  function setCoastRows(show) {
    var tide = $('homeTideRow');
    var ships = $('homeShips');
    var beach = $('homeBeach');
    if (tide) tide.hidden = !show;
    if (ships) ships.hidden = !show;
    if (beach) beach.hidden = !show;
  }
  function refreshLocalStats() {
    loadWeather();
    loadSun();
    loadAir();
    loadSky();
    var show = nearPort();
    setCoastRows(show);
    if (show) {
      loadTides();
      loadShips();
      loadBeach();
    }
  }
  function bindLocate() {
    var btn = $('homeLocate');
    if (!btn) return;
    btn.addEventListener('click', function () {
      btn.disabled = true;
      btn.setAttribute('aria-busy', 'true');
      locateFromDevice().then(function () {
      }, function () {
        if (!place) {
          fail('homeLine', 'Set your location.', function () { bindLocateRetry(); });
          needPlace('homeSun');
          needPlace('homeAir');
          needPlace('homeSkyLine');
          setCoastRows(false);
        }
      }).then(function () {
        btn.disabled = false;
        btn.setAttribute('aria-busy', 'false');
      });
    });
  }
  function bindLocateRetry() {
    var btn = $('homeLocate');
    if (btn) btn.click();
  }
  function todayISO() {
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit'
    }).format(new Date());
  }
  function ymd(date) {
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit'
    }).format(date).replace(/-/g, '');
  }
  function sky(code) {
    var n = Number(code);
    if (n === 0) return 'clear';
    if (n === 1) return 'mostly clear';
    if (n === 2) return 'partly cloudy';
    if (n === 3) return 'overcast';
    if (n === 45 || n === 48) return 'foggy';
    if (n >= 51 && n <= 57) return 'drizzle';
    if (n >= 61 && n <= 67) return 'rain';
    if (n >= 71 && n <= 77) return 'snow';
    if (n >= 80 && n <= 82) return 'showers';
    if (n >= 95) return 'storms';
    return 'fair';
  }
  function fillIcons() {
    if (!window.MONDO_GLYPH) return;
    document.querySelectorAll('[data-icon]').forEach(function (slot) {
      var name = slot.getAttribute('data-icon');
      var colors = window.MONDO_GLYPH.accent(name);
      var modern = document.createElement('span');
      modern.className = 'app-modern';
      var tile = document.createElement('span');
      tile.className = 'app-tile';
      tile.style.setProperty('--app-bg', colors[0]);
      tile.style.setProperty('--app-ink', colors[1]);
      tile.innerHTML = window.MONDO_GLYPH.line(name);
      modern.appendChild(tile);
      var classic = document.createElement('span');
      classic.className = 'app-pixel';
      classic.appendChild(window.MONDO_GLYPH.pixel(name));
      slot.replaceChildren(modern, classic);
    });
  }
  function forecastUrl(spot) {
    return 'https://api.open-meteo.com/v1/forecast?latitude=' + spot.lat +
      '&longitude=' + spot.lon +
      '&current=temperature_2m,weather_code' +
      '&daily=temperature_2m_max,temperature_2m_min,sunrise,sunset' +
      '&hourly=precipitation_probability&forecast_days=2' +
      '&temperature_unit=fahrenheit&timezone=auto';
  }
  function airUrl(spot) {
    return 'https://air-quality-api.open-meteo.com/v1/air-quality?latitude=' + spot.lat +
      '&longitude=' + spot.lon + '&current=us_aqi&timezone=auto';
  }
  function etHourKey(date) {
    var parts = new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23'
    }).formatToParts(date);
    var map = {};
    parts.forEach(function (part) { map[part.type] = part.value; });
    return map.year + '-' + map.month + '-' + map.day + 'T' + map.hour;
  }
  function hourLabel(key) {
    var hour = Number(String(key).slice(11, 13));
    if (!isFinite(hour)) return '';
    return ((hour % 12) || 12) + (hour >= 12 ? 'p' : 'a');
  }
  function nextRain(data) {
    var times = (data && data.hourly && data.hourly.time) || [];
    var pops = (data && data.hourly && data.hourly.precipitation_probability) || [];
    var nowKey = etHourKey(new Date());
    for (var i = 0; i < times.length; i++) {
      var key = String(times[i] || '').slice(0, 13);
      var pop = pops[i];
      if (key >= nowKey && typeof pop === 'number' && pop >= 20) {
        return 'rain ' + hourLabel(key) + ' ' + Math.round(pop) + '%';
      }
    }
    return '';
  }
  function clockLabel(iso) {
    var raw = String(iso || '');
    var match = raw.match(/T(\d{2}):(\d{2})/);
    if (match && !/[zZ]|[+-]\d{2}:\d{2}$/.test(raw)) {
      var hour = Number(match[1]);
      return ((hour % 12) || 12) + ':' + match[2] + (hour >= 12 ? ' PM' : ' AM');
    }
    var time = Date.parse(raw);
    if (!Number.isFinite(time)) return '';
    return new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, hour: 'numeric', minute: '2-digit'
    }).format(new Date(time));
  }
  function aqiLabel(value) {
    var n = Number(value);
    if (!isFinite(n)) return '';
    var band = 'Good';
    if (n > 300) band = 'Hazardous';
    else if (n > 200) band = 'Very unhealthy';
    else if (n > 150) band = 'Unhealthy';
    else if (n > 100) band = 'Unhealthy for sensitive groups';
    else if (n > 50) band = 'Moderate';
    return 'AQI ' + Math.round(n) + ' · ' + band;
  }
  function paintWeather(data) {
    var cur = data && data.current;
    var daily = data && data.daily;
    if (!cur || cur.temperature_2m == null || !daily) {
      fail('homeLine', 'Weather didn’t load.', loadWeather);
      return;
    }
    if (data.timezone) TZ = data.timezone;
    paintPlace();
    var line = Math.round(cur.temperature_2m) + '° · ' + sky(cur.weather_code);
    if (daily.temperature_2m_max && daily.temperature_2m_max[0] != null) {
      line += ' · High ' + Math.round(daily.temperature_2m_max[0]) + '°';
    }
    if (daily.temperature_2m_min && daily.temperature_2m_min[0] != null) {
      line += ' · Low ' + Math.round(daily.temperature_2m_min[0]) + '°';
    }
    var rain = nextRain(data);
    if (rain) line += ' · ' + rain;
    text('homeLine', line);
    setBusy('homeLine', false);
    var link = $('homeWeather');
    if (link) link.setAttribute('aria-label', 'Weather. ' + line);
  }
  function loadWeather() {
    if (!place) { needPlace('homeLine'); return; }
    text('homeLine', 'Loading weather', 'feed-pending');
    setBusy('homeLine', true);
    getJSON(forecastUrl(place)).then(paintWeather).catch(function () {
      fail('homeLine', 'Weather didn’t load.', loadWeather);
    });
  }
  function loadSun() {
    if (!place) { needPlace('homeSun'); return; }
    text('homeSun', 'Loading sunrise and sunset', 'feed-pending');
    setBusy('homeSun', true);
    getJSON(forecastUrl(place)).then(function (data) {
      var daily = data && data.daily;
      var rise = daily && daily.sunrise && clockLabel(daily.sunrise[0]);
      var set = daily && daily.sunset && clockLabel(daily.sunset[0]);
      if (!rise || !set) throw new Error('sun');
      if (data.timezone) TZ = data.timezone;
      text('homeSun', 'Sunrise ' + rise + ' · Sunset ' + set);
      setBusy('homeSun', false);
    }).catch(function () { fail('homeSun', 'Sun times didn’t load.', loadSun); });
  }
  function loadAir() {
    if (!place) { needPlace('homeAir'); return; }
    text('homeAir', 'Loading air quality', 'feed-pending');
    setBusy('homeAir', true);
    getJSON(airUrl(place)).then(function (data) {
      var label = aqiLabel(data && data.current && data.current.us_aqi);
      if (!label) throw new Error('aqi');
      text('homeAir', label);
      setBusy('homeAir', false);
    }).catch(function () { fail('homeAir', 'Air quality didn’t load.', loadAir); });
  }
  function soonest(rows) {
    var best = null;
    rows.forEach(function (row) {
      var when = new Date(row.net);
      if (isNaN(when.getTime()) || when.getTime() < Date.now() - 3600000) return;
      if (!best || when < best.when) best = { when: when, name: row.name, pad: row.pad };
    });
    return best;
  }
  function countPhrase(ms) {
    var abs = Math.abs(ms);
    var days = Math.floor(abs / 86400000);
    var hours = Math.floor(abs / 3600000) % 24;
    var mins = Math.floor(abs / 60000) % 60;
    var secs = Math.floor(abs / 1000) % 60;
    if (ms < -60000) return 'Liftoff was recent';
    if (days > 0) return 'in ' + days + 'd ' + hours + 'h';
    if (hours > 0) return 'in ' + hours + 'h ' + mins + 'm';
    return 'in ' + mins + 'm ' + secs + 's';
  }
  var launchWhen = null;
  var launchDetail = '';
  function paintLaunch() {
    if (!launchWhen) return;
    var phrase = countPhrase(launchWhen.getTime() - Date.now());
    var line = phrase + (launchDetail ? ' · ' + launchDetail : '');
    text('homeLaunchLine', line, String(launchDetail).indexOf('backup schedule') >= 0 ? 'feed-empty' : '');
    var link = $('homeLaunch');
    if (link) link.setAttribute('aria-label', 'Next launch ' + line);
  }
  function promoteLaunch(when) {
    var row = $('homeLaunch');
    var card = row && row.parentElement;
    if (!row || !card || !when) return;
    var delta = when.getTime() - Date.now();
    if (delta < 48 * 3600000 && delta > -3600000 && card.firstElementChild !== row) {
      card.insertBefore(row, card.firstElementChild);
    }
  }
  function armLaunch(when, detail) {
    launchWhen = when;
    launchDetail = detail;
    promoteLaunch(when);
    paintLaunch();
    if (window.__homeLaunchTimer) clearInterval(window.__homeLaunchTimer);
    var left = when.getTime() - Date.now();
    window.__homeLaunchTimer = setInterval(paintLaunch, left < 2 * 3600000 ? 1000 : 30000);
  }
  function loadLaunch() {
    text('homeLaunchLine', 'Loading launches', 'feed-pending');
    getJSON(LAUNCH_API).then(function (data) {
      var rows = (data.results || []).map(function (row) {
        var pad = (row.pad && row.pad.name) || (row.pad && row.pad.location && row.pad.location.name) || 'the pad';
        var rocket = row.rocket && row.rocket.configuration && row.rocket.configuration.name;
        var name = row.name || rocket || 'Launch';
        return { name: name, net: row.net || row.window_start || '', pad: pad };
      });
      var next = soonest(rows);
      if (!next) throw new Error('empty');
      armLaunch(next.when, next.name + ' from ' + next.pad);
    }).catch(function () { fail('homeLaunchLine', 'Launch list didn’t load.', loadLaunch); });
  }
  function shortDate(iso) {
    var parts = String(iso || '').split('-');
    if (parts.length < 3) return iso;
    var when = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
    return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' }).format(when);
  }
  function loadShips() {
    text('homeShipLine', 'Loading sailings', 'feed-pending');
    getJSON('/cruises/canaveral-deals.json').then(function (data) {
      var today = todayISO();
      var next = null;
      (data.deals || []).forEach(function (deal) {
        if (!deal || !deal.sailDate || deal.sailDate < today) return;
        if (!next || deal.sailDate < next.sailDate) next = deal;
      });
      if (!next) text('homeShipLine', 'No dated Port Canaveral sailing', 'feed-empty');
      else text('homeShipLine', (next.ship || 'Sailing') + ' · ' + shortDate(next.sailDate));
      var link = $('homeShips');
      if (link) link.setAttribute('aria-label', 'Next sailing. ' + ($('homeShipLine') ? $('homeShipLine').textContent : ''));
    }).catch(function () { fail('homeShipLine', 'Sailings didn’t load.', loadShips); });
  }
  function loadBeach() {
    text('homeBeachLine', 'Checking the beach', 'feed-pending');
    if (!window.MONDO_BEACH) {
      fail('homeBeachLine', 'Beach call didn’t load.', loadBeach);
      return;
    }
    window.MONDO_BEACH.load().then(function (call) {
      text('homeBeachLine', call.line);
      var link = $('homeBeach');
      if (link) link.setAttribute('aria-label', 'Beach. ' + call.line);
    }).catch(function () { fail('homeBeachLine', 'Beach call didn’t load.', loadBeach); });
  }
  function loadSky() {
    if (!place) { needPlace('homeSkyLine'); return; }
    text('homeSkyLine', 'Checking the night', 'feed-pending');
    if (!window.MONDO_SKY) {
      fail('homeSkyLine', 'The sky didn’t load.', loadSky);
      return;
    }
    window.MONDO_SKY.load().then(function (sky) {
      text('homeSkyLine', sky.line);
      var link = $('homeSky');
      if (link) link.setAttribute('aria-label', 'Sky. Tonight over ' + place.name + '. ' + sky.line);
    }).catch(function () { fail('homeSkyLine', 'The sky didn’t load.', loadSky); });
  }
  function loadTides() {
    text('homeTide', 'Loading the tide', 'feed-pending');
    var start = ymd(new Date());
    var url = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?station=8721604&product=predictions&datum=MLLW&time_zone=lst_ldt&units=english&interval=hilo&format=json&begin_date=' + start + '&range=48';
    (window.MONDO_TIDE ? window.MONDO_TIDE.get(url) : getJSON(url)).then(function (data) {
      var rows = data.predictions || [];
      var now = Date.now();
      var next = null;
      rows.forEach(function (row) {
        var match = String(row.t || '').match(/(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/);
        if (!match) return;
        var when = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]), Number(match[4]), Number(match[5]));
        if (when.getTime() < now - 60000) return;
        if (!next || when < next.when) next = { when: when, type: row.type, v: Number(row.v) };
      });
      if (!next) throw new Error('empty');
      var kind = next.type === 'H' ? 'High' : 'Low';
      var clock = next.when.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
      text('homeTide', kind + ' ' + clock + ', ' + next.v.toFixed(1) + ' ft at Port Canaveral');
    }).catch(function () { fail('homeTide', 'Tide didn’t load.', loadTides); });
  }
  function shortCompany(name) {
    return String(name || '').replace(/\s+/g, ' ').trim()
      .replace(/,?\s+(Inc\.?|Incorporated|Corp\.?|Corporation|Company|Co\.?|Ltd\.?|Limited|PLC|N\.V\.|S\.A\.|L\.P\.|LLC)\.?$/i, '')
      .replace(/,\s*$/, '')
      .trim();
  }
  function signedPct(value) {
    var n = Number(value);
    if (!isFinite(n)) return '';
    var text = Math.abs(n).toFixed(1).replace(/\.0$/, '') + '%';
    if (n > 0) return '+' + text;
    if (n < 0) return '−' + text;
    return text;
  }
  function etDate(iso) {
    var time = Date.parse(iso || '');
    if (!Number.isFinite(time)) return '';
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit'
    }).format(new Date(time));
  }
  function addDays(ymd, count) {
    var date = new Date(ymd + 'T12:00:00Z');
    date.setUTCDate(date.getUTCDate() + count);
    return date.toISOString().slice(0, 10);
  }
  function tradingGap(iso) {
    var start = etDate(iso);
    var today = todayISO();
    if (!start || start >= today) return 0;
    var gap = 0;
    var cursor = addDays(start, 1);
    while (cursor <= today && gap < 12) {
      var day = new Date(cursor + 'T12:00:00Z').getUTCDay();
      if (day !== 0 && day !== 6) gap += 1;
      cursor = addDays(cursor, 1);
    }
    return gap;
  }
  function shortWhen(iso) {
    var time = Date.parse(iso || '');
    if (!Number.isFinite(time)) return '';
    return new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, month: 'short', day: 'numeric'
    }).format(new Date(time));
  }
  function topPick(data) {
    var list = data && Array.isArray(data.stocks) ? data.stocks.filter(function (row) {
      return row && row.symbol && typeof row.price === 'number';
    }) : [];
    list.sort(function (a, b) {
      var aSwing = a.swingEligible && typeof a.swingScore === 'number' && a.swingScore >= 20 ? 1 : 0;
      var bSwing = b.swingEligible && typeof b.swingScore === 'number' && b.swingScore >= 20 ? 1 : 0;
      if (aSwing !== bSwing) return bSwing - aSwing;
      var left = typeof a.rankScore === 'number' ? a.rankScore : (a.score || 0);
      var right = typeof b.rankScore === 'number' ? b.rankScore : (b.score || 0);
      return right - left || String(a.symbol).localeCompare(String(b.symbol));
    });
    return list[0] || null;
  }
  function paintStock(data) {
    var line = $('homeStockLine');
    if (!line) return;
    var row = topPick(data);
    var stale = !data || !data.fetchedAt || tradingGap(data.fetchedAt) > 3;
    if (!row && (!data || !data.fetchedAt)) {
      fail('homeStockLine', 'The screener didn’t load.', loadStock);
      return;
    }
    if (!row) {
      text('homeStockLine', 'No screened stock in this snapshot.', 'feed-empty');
      return;
    }
    if (stale) {
      text('homeStockLine', 'Saved screen · as of ' + (shortWhen(data && data.fetchedAt) || 'an earlier day'), 'feed-empty');
      return;
    }
    line.classList.remove('feed-pending', 'feed-error', 'feed-empty');
    line.replaceChildren();
    line.appendChild(document.createTextNode(row.symbol + ' $' + row.price.toFixed(2) + ' '));
    if (typeof row.dayChange === 'number') {
      var change = document.createElement('span');
      change.className = row.dayChange < 0 ? 'home-brief-down' : (row.dayChange > 0 ? 'home-brief-up' : '');
      change.textContent = signedPct(row.dayChange);
      line.appendChild(change);
    }
    line.setAttribute('data-saved', '1');
    rememberLine('homeStockLine', line.textContent);
    var link = line.closest('a');
    if (link) {
      link.setAttribute('aria-busy', 'false');
      link.removeAttribute('aria-label');
    }
  }
  /* One small file replaces the full screener snapshot and recipe index here.
     Both lines share a single request. A missing file rejects, and each line
     falls back to its usual "didn't load" message with Retry. */
  var homeSummaryRequest = null;
  function getHomeSummary() {
    if (!homeSummaryRequest) {
      homeSummaryRequest = getJSON('/home-summary.json').catch(function (err) {
        homeSummaryRequest = null;
        throw err;
      });
    }
    return homeSummaryRequest;
  }
  function stockSnapshot(data) {
    var stock = data && data.stock;
    if (!stock || typeof stock !== 'object') return null;
    var pick = stock.pick;
    return {
      fetchedAt: stock.fetchedAt,
      stocks: pick && typeof pick === 'object' ? [pick] : []
    };
  }
  function loadStock() {
    text('homeStockLine', 'Loading the screener', 'feed-pending');
    getHomeSummary().then(function (data) {
      paintStock(stockSnapshot(data));
    }, function () { paintStock(null); });
  }
  function loadTropics() {
    text('homeTropics', 'Loading the Atlantic', 'feed-pending');
    var url = 'https://services9.arcgis.com/RHVPKKiFTONKtxq3/arcgis/rest/services/Active_Hurricanes_v1/FeatureServer/1/query?where=' +
      encodeURIComponent("BASIN='AL'") + '&outFields=STORMNAME,STORMTYPE&returnGeometry=false&f=json';
    getJSON(url).then(function (data) {
      var features = data.features || [];
      if (!features.length) {
        text('homeTropics', 'No active Atlantic storms', 'feed-empty');
        return;
      }
      var names = features.map(function (feat) {
        var attr = feat.attributes || {};
        var name = attr.STORMNAME || 'Storm';
        var kind = attr.STORMTYPE || '';
        return kind ? name + ' (' + kind + ')' : name;
      });
      text('homeTropics', names.join(', '));
    }).catch(function () { fail('homeTropics', 'Storm list didn’t load.', loadTropics); });
  }

  function parkCounter() {
    var visits = document.querySelector('.home-visits');
    var foot = document.querySelector('footer.site-footer .wrap');
    if (visits && foot && foot.lastElementChild !== visits) foot.appendChild(visits);
  }
  function etDayKey() {
    var bit = {};
    new Intl.DateTimeFormat('en-US', {
      timeZone: 'America/New_York',
      year: 'numeric', month: '2-digit', day: '2-digit'
    }).formatToParts(new Date()).forEach(function (part) {
      if (part.type !== 'literal') bit[part.type] = part.value;
    });
    return bit.year && bit.month && bit.day ? bit.year + '-' + bit.month + '-' + bit.day : '';
  }
  function dayNumber(key) {
    var parts = String(key || '').split('-');
    if (parts.length !== 3) return 0;
    return Math.floor(Date.UTC(+parts[0], +parts[1] - 1, +parts[2]) / 86400000);
  }
  function loadRecipe() {
    text('homeRecipeLine', 'Loading a recipe', 'feed-pending');
    getHomeSummary().then(function (data) {
      var items = (data && data.recipes || []).filter(function (row) {
        return row && row[0] && String(row[1] || '').trim();
      });
      if (!items.length) throw new Error('empty');
      var index = dayNumber(etDayKey()) % items.length;
      if (index < 0) index += items.length;
      var row = items[index];
      var title = String(row[1]).trim();
      text('homeRecipeLine', title);
      var link = $('homeRecipe');
      if (!link) return;
      link.href = '/recipes/#/recipe/' + encodeURIComponent(row[0]);
      link.setAttribute('aria-label', 'Backyard Chef recipe. ' + title);
    }).catch(function () { fail('homeRecipeLine', 'Recipe didn’t load.', loadRecipe); });
  }
  document.addEventListener('DOMContentLoaded', parkCounter);
  function whenIdle(fn) {
    function start() {
      if (typeof requestIdleCallback === 'function') requestIdleCallback(fn, { timeout: 2000 });
      else setTimeout(fn, 0);
    }
    if (document.readyState === 'complete') start();
    else window.addEventListener('load', start);
  }
  if (location.hash === '#guestbook') location.replace('/guestbook/');
  fillIcons();
  greet();
  paintSaved();
  bindLocate();
  setCoastRows(false);
  loadPlace().then(function (found) { if (found) refreshLocalStats(); });
  loadLaunch();
  whenIdle(loadStock);
  loadTropics();
  whenIdle(loadRecipe);
})();
