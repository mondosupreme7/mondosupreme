/* Cocoa Beach call. Public forecast, Trident Pier tide, and Weather Service alerts. Not a lifeguard. */
(function () {
  'use strict';
  var LAT = 28.32;
  var LON = -80.61;
  var TZ = 'America/New_York';

  function clock(ms) {
    return new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, hour: 'numeric', minute: '2-digit'
    }).format(new Date(ms));
  }
  function hourKey(date) {
    var parts = new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23'
    }).formatToParts(date);
    var map = {};
    parts.forEach(function (part) { map[part.type] = part.value; });
    return map.year + '-' + map.month + '-' + map.day + 'T' + map.hour;
  }
  function ymd(date) {
    return hourKey(date).slice(0, 10).replace(/-/g, '');
  }
  function atLeast(list, start, hours, pred) {
    var end = Math.min(list.length, start + hours);
    for (var i = start; i < end; i++) if (pred(list[i], i)) return true;
    return false;
  }
  function maxOf(list, start, hours) {
    var best = null;
    var end = Math.min(list.length, start + hours);
    for (var i = start; i < end; i++) {
      if (typeof list[i] === 'number' && (best == null || list[i] > best)) best = list[i];
    }
    return best;
  }
  function indexOfHour(times, date) {
    var key = hourKey(date);
    for (var i = 0; i < times.length; i++) {
      if (String(times[i]).slice(0, 13) >= key) return i;
    }
    return 0;
  }
  function round(n) {
    return Math.round(n);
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
  function nextTide(rows) {
    var now = Date.now();
    var next = null;
    (rows || []).forEach(function (row) {
      var t = etMs(row.t);
      if (!t || t < now) return;
      if (!next || t < next.t) next = { t: t, type: row.type === 'H' ? 'High' : 'Low', v: Number(row.v) };
    });
    return next;
  }
  function alertRead(data) {
    var stay = '';
    var care = '';
    var features = data && data.features || [];
    features.forEach(function (feat) {
      var props = feat && feat.properties || {};
      var event = String(props.event || '');
      var blob = event + ' ' + String(props.severity || '') + ' ' + String(props.headline || '');
      if (!/rip current|beach hazard|high surf|thunderstorm|tornado|special marine|lightning|coastal flood/i.test(blob)) return;
      var hard = /warning|extreme|severe/i.test(blob) && !/watch|advisory|statement/i.test(event);
      if (/warning/i.test(event) || hard) {
        if (!stay) stay = event;
      } else if (!care) care = event;
    });
    return { stay: stay, care: care };
  }
  function daylight(now, days) {
    if (!days || !days.sunrise || !days.sunset) return true;
    var t = now.getTime();
    var rise = etMs(days.sunrise[0]);
    var set = etMs(days.sunset[0]);
    if (t < rise) return false;
    if (t > set) return false;
    return true;
  }
  function nextSunrise(days, now) {
    if (!days || !days.sunrise) return 0;
    var t = now.getTime();
    for (var i = 0; i < days.sunrise.length; i++) {
      var ms = etMs(days.sunrise[i]);
      if (ms > t) return ms;
    }
    return etMs(days.sunrise[0]);
  }
  function decide(pack) {
    var now = new Date();
    var wx = pack.wx || {};
    var hourly = wx.hourly || {};
    var daily = wx.daily || {};
    var current = wx.current || {};
    var times = hourly.time || [];
    var i = indexOfHour(times, now);
    var codes = hourly.weather_code || [];
    var pops = hourly.precipitation_probability || [];
    var gusts = hourly.wind_gusts_10m || [];
    var winds = hourly.wind_speed_10m || [];
    var waves = pack.waves || [];
    var water = pack.water;
    var wi = pack.waveIndex || 0;
    var wave = typeof waves[wi] === 'number' ? waves[wi] : null;
    var windNow = typeof current.wind_speed_10m === 'number' ? current.wind_speed_10m : maxOf(winds, i, 1);
    var gustNow = typeof current.wind_gusts_10m === 'number' ? current.wind_gusts_10m : maxOf(gusts, i, 1);
    var gustSoon = maxOf(gusts, i, 4);
    var windSoon = maxOf(winds, i, 4);
    var popSoon = maxOf(pops, i, 4);
    var storm = (typeof current.weather_code === 'number' && current.weather_code >= 95) || atLeast(codes, i, 4, function (code) { return code >= 95; });
    var rainSoon = (popSoon != null && popSoon >= 70) || atLeast(codes, i, 3, function (code) {
      return code === 65 || code === 67 || code >= 80;
    });
    var alerts = pack.alerts || { stay: '', care: '' };
    var tide = pack.tide;
    var facts = [];
    if (water != null) facts.push({ label: 'Water', value: round(water) + '°' });
    facts.push({ label: 'Waves', value: wave == null ? '—' : wave.toFixed(1).replace(/\.0$/, '') + ' ft', tone: wave != null && wave >= 4 ? 'down' : '' });
    var windBit = windNow == null ? '—' : round(windNow) + ' mph';
    if (gustNow != null) windBit += ' · gust ' + round(gustNow);
    facts.push({ label: 'Wind', value: windBit, tone: (gustSoon != null && gustSoon >= 28) || (windSoon != null && windSoon >= 20) ? 'down' : '' });
    facts.push({ label: 'Rain', value: popSoon == null ? '—' : round(popSoon) + '% soon', tone: popSoon != null && popSoon >= 50 ? 'down' : '' });
    if (tide) facts.push({ label: 'Tide', value: tide.type + ' ' + clock(tide.t) });
    var uv = current.uv_index;
    if (typeof uv !== 'number' && daily.uv_index_max) uv = daily.uv_index_max[0];
    if (typeof uv === 'number' && daylight(now, daily)) facts.push({ label: 'UV', value: String(round(uv)), tone: uv >= 8 ? 'down' : '' });

    var verdict = 'Go';
    var why = '';
    if (!daylight(now, daily)) {
      verdict = 'Not tonight';
      why = 'The beach is dark. Sunrise is ' + clock(nextSunrise(daily, now)) + '.';
    } else if (alerts.stay) {
      verdict = 'Stay home';
      why = alerts.stay + '.';
    } else if (storm) {
      verdict = 'Stay home';
      why = 'Thunder is in the forecast for the next few hours.';
    } else if ((gustSoon != null && gustSoon >= 30) || (windSoon != null && windSoon >= 22)) {
      verdict = 'Stay home';
      why = 'The wind is too strong for a swim. Gusts ' + round(gustSoon != null ? gustSoon : windNow) + ' mph.';
    } else if (wave != null && wave >= 5) {
      verdict = 'Stay home';
      why = 'Waves are about ' + wave.toFixed(1).replace(/\.0$/, '') + ' ft.';
    } else if (rainSoon && popSoon != null && popSoon >= 70) {
      verdict = 'Stay home';
      why = 'Rain is likely, about ' + round(popSoon) + '%.';
    } else {
      var cares = [];
      if (alerts.care) cares.push(alerts.care);
      if (wave != null && wave >= 3) cares.push('waves ' + wave.toFixed(1).replace(/\.0$/, '') + ' ft');
      if (wave == null) cares.push('the surf reading did not load');
      if ((gustSoon != null && gustSoon >= 24) || (windSoon != null && windSoon >= 15)) cares.push('gusts ' + round(gustSoon != null ? gustSoon : windNow) + ' mph');
      if (popSoon != null && popSoon >= 40) cares.push('rain chance ' + round(popSoon) + '%');
      if (typeof uv === 'number' && uv >= 8) cares.push('UV ' + round(uv));
      if (cares.length) {
        verdict = 'Go, with care';
        why = cares[0].charAt(0).toUpperCase() + cares[0].slice(1) + (cares.length > 1 ? '. Also ' + cares.slice(1).join(', ') : '') + '.';
      } else {
        why = 'Wind ' + round(windNow || 0) + ' mph, waves ' + (wave == null ? 'unknown' : wave.toFixed(1).replace(/\.0$/, '') + ' ft') + ', and no rain in the next few hours.';
      }
    }
    var line = verdict;
    if (verdict === 'Not tonight') line = 'Not tonight · sunrise ' + clock(nextSunrise(daily, now));
    else if (verdict === 'Stay home' && storm) line = 'Stay home · thunder';
    else if (verdict === 'Stay home' && wave != null && wave >= 5) line = 'Stay home · waves ' + wave.toFixed(1).replace(/\.0$/, '') + ' ft';
    else if (verdict === 'Go' && wave != null) line = 'Go · waves ' + wave.toFixed(1).replace(/\.0$/, '') + ' ft';
    else if (verdict === 'Go, with care' && wave != null) line = 'Go, with care · waves ' + wave.toFixed(1).replace(/\.0$/, '') + ' ft';
    return { verdict: verdict, why: why, line: line, facts: facts, when: now.getTime() };
  }
  function load() {
    var meteo = 'https://api.open-meteo.com/v1/forecast?latitude=' + LAT + '&longitude=' + LON +
      '&current=temperature_2m,weather_code,wind_speed_10m,wind_gusts_10m,precipitation,uv_index' +
      '&hourly=precipitation_probability,weather_code,wind_speed_10m,wind_gusts_10m' +
      '&daily=sunrise,sunset,uv_index_max&forecast_days=2&timezone=America%2FNew_York&temperature_unit=fahrenheit&wind_speed_unit=mph';
    var marine = 'https://marine-api.open-meteo.com/v1/marine?latitude=' + LAT + '&longitude=' + LON +
      '&hourly=wave_height,sea_surface_temperature&forecast_days=2&timezone=America%2FNew_York&length_unit=imperial&temperature_unit=fahrenheit';
    var alerts = 'https://api.weather.gov/alerts/active?point=' + LAT.toFixed(2) + ',' + LON.toFixed(2);
    var tide = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?station=8721604&product=predictions&datum=MLLW&time_zone=lst_ldt&units=english&interval=hilo&format=json&begin_date=' + ymd(new Date()) + '&range=48';
    return Promise.all([
      fetch(meteo).then(function (res) { if (!res.ok) throw new Error('wx'); return res.json(); }),
      fetch(marine).then(function (res) { return res.ok ? res.json() : {}; }).catch(function () { return {}; }),
      fetch(alerts, { headers: { Accept: 'application/geo+json' } }).then(function (res) { return res.ok ? res.json() : {}; }).catch(function () { return {}; }),
      (window.MONDO_TIDE ? window.MONDO_TIDE.get(tide) : fetch(tide).then(function (res) { return res.ok ? res.json() : {}; })).catch(function () { return {}; })
    ]).then(function (parts) {
      var sea = parts[1].hourly || {};
      var times = sea.time || [];
      var wi = indexOfHour(times, new Date());
      var water = sea.sea_surface_temperature && sea.sea_surface_temperature[wi];
      return decide({
        wx: parts[0],
        waves: sea.wave_height || [],
        waveIndex: wi,
        water: typeof water === 'number' ? water : null,
        alerts: alertRead(parts[2]),
        tide: nextTide(parts[3].predictions)
      });
    });
  }
  function paint(call) {
    var title = document.getElementById('callTitle');
    var why = document.getElementById('callWhy');
    var tape = document.getElementById('callTape');
    var fresh = document.getElementById('callFresh');
    if (!title) return;
    title.textContent = call.verdict;
    title.classList.remove('is-go', 'is-care', 'is-stay');
    if (call.verdict === 'Go') title.classList.add('is-go');
    else if (call.verdict === 'Go, with care') title.classList.add('is-care');
    else if (call.verdict === 'Stay home') title.classList.add('is-stay');
    if (why) why.textContent = call.why;
    if (tape) {
      tape.hidden = !call.facts.length;
      tape.replaceChildren();
      call.facts.forEach(function (fact) {
        var node = document.createElement('div');
        node.className = 'today-stat' + (fact.tone ? ' is-' + fact.tone : '');
        var label = document.createElement('span');
        label.className = 'today-stat-label';
        label.textContent = fact.label;
        var value = document.createElement('strong');
        value.className = 'today-stat-value';
        value.textContent = fact.value;
        node.appendChild(label);
        node.appendChild(value);
        tape.appendChild(node);
      });
    }
    if (fresh) {
      fresh.removeAttribute('aria-busy');
      fresh.textContent = 'Cocoa Beach · Trident Pier tide · ' + clock(call.when);
    }
  }
  function boot() {
    if (!document.getElementById('callTitle')) return;
    var year = document.getElementById('yr');
    if (year) year.textContent = String(new Date().getFullYear());
    load().then(paint).catch(function () {
      var why = document.getElementById('callWhy');
      var fresh = document.getElementById('callFresh');
      if (why) why.textContent = 'The beach call did not load.';
      if (fresh) {
        fresh.removeAttribute('aria-busy');
        var retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'btn';
        retry.textContent = 'Retry';
        retry.addEventListener('click', function () { boot(); });
        fresh.textContent = '';
        fresh.appendChild(retry);
      }
    });
  }
  window.MONDO_BEACH = { load: load };
  boot();
})();
