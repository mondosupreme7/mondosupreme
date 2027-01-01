/* Cocoa porch. A clock you can read from the kitchen. */
(function () {
  'use strict';
  var TZ = 'America/New_York';
  var LAT = 28.36;
  var LON = -80.74;
  var LAUNCH = 'https://ll.thespacedevs.com/2.2.0/launch/upcoming/?location__ids=12,27&limit=5';

  function $(id) { return document.getElementById(id); }
  function clock(ms) {
    return new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, hour: 'numeric', minute: '2-digit'
    }).format(new Date(ms));
  }
  function ymd(date) {
    var map = {};
    new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit'
    }).formatToParts(date).forEach(function (part) { map[part.type] = part.value; });
    return map.year + map.month + map.day;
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
  function countPhrase(ms) {
    var abs = Math.abs(ms);
    var days = Math.floor(abs / 86400000);
    var hours = Math.floor(abs / 3600000) % 24;
    var mins = Math.floor(abs / 60000) % 60;
    if (ms < -60000) return 'just flew';
    if (days > 0) return 'in ' + days + 'd ' + hours + 'h';
    if (hours > 0) return 'in ' + hours + 'h ' + mins + 'm';
    return 'in ' + mins + 'm ' + (Math.floor(abs / 1000) % 60) + 's';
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
    return { node: node, value: v };
  }

  var tideText = '—';
  var launchWhen = 0;
  var launchName = '';
  var moonText = '—';
  var beachText = '—';
  var launchNode = null;

  function paintClock() {
    var now = new Date();
    var face = clock(now.getTime());
    var day = new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, weekday: 'long', month: 'long', day: 'numeric'
    }).format(now);
    if ($('porchClock')) $('porchClock').textContent = face;
    if ($('porchDate')) $('porchDate').textContent = day;
    if (launchNode && launchWhen) launchNode.textContent = countPhrase(launchWhen - Date.now());
  }
  function speak() {
    var face = $('porchClock') ? $('porchClock').textContent : '';
    var launchBit = launchName ? launchName + (launchWhen ? ' ' + countPhrase(launchWhen - Date.now()) : '') : '';
    var node = $('porchSpoken');
    if (node) node.textContent = [face, tideText, launchBit, moonText, beachText].filter(Boolean).join('. ');
  }
  function fillTape() {
    var tape = $('porchTape');
    if (!tape) return;
    tape.hidden = false;
    tape.replaceChildren();
    var launch = stat('Launch', launchWhen ? countPhrase(launchWhen - Date.now()) : (launchName || '—'));
    launchNode = launch.value;
    tape.appendChild(stat('Tide', tideText).node);
    tape.appendChild(launch.node);
    tape.appendChild(stat('Moon', moonText).node);
    tape.appendChild(stat('Beach', beachText).node);
  }
  function loadTide() {
    var url = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?station=8721604&product=predictions&datum=MLLW&time_zone=lst_ldt&units=english&interval=hilo&format=json&begin_date=' + ymd(new Date()) + '&range=48';
    return (window.MONDO_TIDE ? window.MONDO_TIDE.get(url) : fetch(url).then(function (res) { return res.ok ? res.json() : {}; })).then(function (data) {
      var now = Date.now();
      var next = null;
      (data.predictions || []).forEach(function (row) {
        var t = etMs(row.t);
        if (!t || t < now) return;
        if (!next || t < next.t) next = { t: t, type: row.type === 'H' ? 'High' : 'Low' };
      });
      tideText = next ? next.type + ' ' + clock(next.t) : 'No tide in the next two days';
    }).catch(function () { tideText = 'Tide didn’t load'; });
  }
  function loadLaunch() {
    return fetch(LAUNCH).then(function (res) { if (!res.ok) throw new Error('launch'); return res.json(); }).then(function (data) {
      var best = null;
      (data.results || []).forEach(function (row) {
        var when = new Date(row.net || row.window_start || '');
        if (isNaN(when.getTime()) || when.getTime() < Date.now() - 3600000) return;
        if (!best || when < best.when) best = { when: when, name: row.name || 'Launch' };
      });
      if (!best) { launchName = 'Nothing on the list'; launchWhen = 0; return; }
      launchWhen = best.when.getTime();
      launchName = best.name;
    }).catch(function () { launchName = 'Launch list didn’t load'; launchWhen = 0; });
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
  function loadMoon() {
    var meteo = 'https://api.open-meteo.com/v1/forecast?latitude=' + LAT + '&longitude=' + LON + '&daily=sunrise&forecast_days=1&timezone=America%2FNew_York';
    return fetch(meteo).then(function (res) { if (!res.ok) throw new Error('sun'); return res.json(); }).then(function (forecast) {
      var off = Number(forecast.utc_offset_seconds);
      if (!isFinite(off)) off = -18000;
      var sign = off < 0 ? '-' : '+';
      var abs = Math.abs(off);
      var hh = String(Math.floor(abs / 3600));
      var mm = String(Math.floor((abs % 3600) / 60));
      if (hh.length < 2) hh = '0' + hh;
      if (mm.length < 2) mm = '0' + mm;
      var day = ymd(new Date());
      var iso = day.slice(0, 4) + '-' + day.slice(4, 6) + '-' + day.slice(6);
      var url = 'https://api.met.no/weatherapi/sunrise/3.0/moon?lat=' + LAT + '&lon=' + LON + '&date=' + iso + '&offset=' + encodeURIComponent(sign + hh + ':' + mm);
      return fetch(url).then(function (res) { if (!res.ok) throw new Error('moon'); return res.json(); });
    }).then(function (data) {
      var phase = data && data.properties && data.properties.moonphase;
      moonText = typeof phase === 'number' ? moonName(phase) : 'Moon didn’t load';
    }).catch(function () { moonText = 'Moon didn’t load'; });
  }
  function loadBeach() {
    if (!window.MONDO_BEACH) { beachText = 'Beach call didn’t load'; return Promise.resolve(); }
    return window.MONDO_BEACH.load().then(function (call) {
      beachText = call.line || call.verdict || '—';
      var title = $('porchCall');
      var why = $('porchWhy');
      if (title) {
        title.textContent = call.verdict || 'Beach call';
        title.classList.remove('is-go', 'is-care', 'is-stay');
        if (call.verdict === 'Go') title.classList.add('is-go');
        else if (call.verdict === 'Go, with care') title.classList.add('is-care');
        else title.classList.add('is-stay');
      }
      if (why) why.textContent = call.why || '';
    }).catch(function () {
      beachText = 'Beach call didn’t load';
      if ($('porchCall')) $('porchCall').textContent = 'The beach call didn’t load';
    });
  }
  function boot() {
    var year = $('yr');
    if (year) year.textContent = String(new Date().getFullYear());
    paintClock();
    setInterval(paintClock, 1000);
    Promise.all([loadTide(), loadLaunch(), loadMoon(), loadBeach()]).then(function () {
      fillTape();
      speak();
      setInterval(speak, 60000);
    });
  }
  boot();
})();
