/* From Cocoa, will you see the next Cape launch? Cloud over the pads, not a guarantee. */
(function () {
  'use strict';
  var TZ = 'America/New_York';
  var PAD_LAT = 28.47;
  var PAD_LON = -80.55;
  var LAUNCH = 'https://ll.thespacedevs.com/2.2.0/launch/upcoming/?location__ids=12,27&limit=8';

  function $(id) { return document.getElementById(id); }
  function clock(ms) {
    return new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit'
    }).format(new Date(ms));
  }
  function hourKey(date) {
    var map = {};
    new Intl.DateTimeFormat('en-US', {
      timeZone: TZ, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit'
    }).formatToParts(date).forEach(function (part) { map[part.type] = part.value; });
    var hour = map.hour === '24' ? '00' : map.hour;
    return map.year + '-' + map.month + '-' + map.day + 'T' + hour;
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
  function indexOfHour(times, date) {
    var key = hourKey(date);
    var i;
    for (i = 0; i < times.length; i++) {
      if (String(times[i]).slice(0, 13) >= key) return i;
    }
    return -1;
  }
  function isDay(ms, daily) {
    var key = hourKey(new Date(ms)).slice(0, 10);
    var days = daily.time || [];
    var i = -1;
    var n;
    for (n = 0; n < days.length; n++) if (days[n] === key) i = n;
    if (i < 0) return null;
    var rise = etMs(daily.sunrise[i]);
    var set = etMs(daily.sunset[i]);
    if (!rise || !set) return null;
    return ms >= rise && ms <= set;
  }
  function callIt(cloud, low, code, day) {
    var thunder = code >= 95;
    var wet = (code >= 51 && code <= 67) || (code >= 80 && code <= 82) || code === 65;
    if (thunder) return { verdict: "You won't see it", why: 'Thunder is in the forecast over the cape. Stay under a roof.', tone: 'is-stay' };
    if (wet || cloud >= 80) return { verdict: "You won't see it", why: 'The cape is clouded over, about ' + cloud + '% cover.', tone: 'is-stay' };
    if (day && cloud < 40) return { verdict: "You'll see the climb", why: 'Daylight and thin cloud. From Cocoa, face east-northeast.', tone: 'is-go' };
    if (day) return { verdict: 'You might see the climb', why: 'Daylight, but cloud cover is about ' + cloud + '%. Look east-northeast when you hear it.', tone: 'is-care' };
    if (cloud < 35 && (low == null || low < 45)) return { verdict: "You'll see the flame", why: "It's dark and the cape is mostly clear. The flame shows from Cocoa if you face east-northeast.", tone: 'is-go' };
    if (cloud < 70) return { verdict: "You'll see a glow", why: 'A night launch under broken cloud, about ' + cloud + '%. Expect a glow, not the whole stack.', tone: 'is-care' };
    return { verdict: "You won't see it", why: 'Too much cloud over the cape, about ' + cloud + '%.', tone: 'is-stay' };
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
  function paint(pack) {
    var title = $('winTitle');
    var why = $('winWhy');
    var tape = $('winTape');
    var fresh = $('winFresh');
    if (title) {
      title.textContent = pack.verdict;
      title.classList.remove('is-go', 'is-care', 'is-stay');
      if (pack.tone) title.classList.add(pack.tone);
    }
    if (why) why.textContent = pack.why;
    if (tape) {
      tape.hidden = false;
      tape.replaceChildren();
      pack.facts.forEach(function (fact) { tape.appendChild(stat(fact[0], fact[1])); });
    }
    if (fresh) {
      fresh.removeAttribute('aria-busy');
      fresh.textContent = pack.fresh;
    }
  }
  function fail(message) {
    paint({
      verdict: 'The window didn’t load',
      why: message,
      tone: '',
      facts: [],
      fresh: ''
    });
    var fresh = $('winFresh');
    if (!fresh) return;
    var retry = document.createElement('button');
    retry.type = 'button';
    retry.className = 'btn';
    retry.textContent = 'Retry';
    retry.addEventListener('click', boot);
    fresh.appendChild(retry);
  }
  function boot() {
    var year = $('yr');
    if (year) year.textContent = String(new Date().getFullYear());
    var meteo = 'https://api.open-meteo.com/v1/forecast?latitude=' + PAD_LAT + '&longitude=' + PAD_LON +
      '&hourly=cloud_cover,cloud_cover_low,weather_code&daily=sunrise,sunset&forecast_days=7&timezone=America%2FNew_York';
    Promise.all([
      fetch(LAUNCH).then(function (res) { if (!res.ok) throw new Error('launch'); return res.json(); }),
      fetch(meteo).then(function (res) { if (!res.ok) throw new Error('cloud'); return res.json(); })
    ]).then(function (parts) {
      var best = null;
      (parts[0].results || []).forEach(function (row) {
        var when = new Date(row.net || row.window_start || '');
        if (isNaN(when.getTime()) || when.getTime() < Date.now() - 20 * 60000) return;
        if (!best || when < best.when) {
          var pad = (row.pad && (row.pad.name || (row.pad.location && row.pad.location.name))) || 'the cape';
          best = { when: when, name: row.name || 'Launch', pad: String(pad).slice(0, 42) };
        }
      });
      if (!best) {
        paint({
          verdict: 'Nothing soon',
          why: 'No Cape launch on the list.',
          tone: '',
          facts: [['Look', 'East-northeast']],
          fresh: 'Cocoa · the pads'
        });
        return;
      }
      var hourly = parts[1].hourly || {};
      var times = hourly.time || [];
      var i = indexOfHour(times, best.when);
      var day = isDay(best.when.getTime(), parts[1].daily || {});
      var facts = [
        ['When', clock(best.when.getTime())],
        ['Look', 'East-northeast'],
        ['Pad', best.pad]
      ];
      var cloudRaw = hourly.cloud_cover && hourly.cloud_cover[i];
      if (typeof cloudRaw !== 'number' || day == null) {
        paint({
          verdict: 'Too far to call',
          why: best.name + ' is on the list, but the cloud forecast does not reach it yet. From Cocoa, the pads are east-northeast.',
          tone: 'is-care',
          facts: facts,
          fresh: best.name
        });
        return;
      }
      var cloud = Math.round(cloudRaw);
      var lowRaw = hourly.cloud_cover_low && hourly.cloud_cover_low[i];
      var low = typeof lowRaw === 'number' ? Math.round(lowRaw) : null;
      var codeRaw = hourly.weather_code && hourly.weather_code[i];
      var code = typeof codeRaw === 'number' ? codeRaw : 0;
      var seen = callIt(cloud, low, code, day);
      facts.splice(1, 0, ['Cloud', cloud + '%']);
      paint({
        verdict: seen.verdict,
        why: best.name + '. ' + seen.why,
        tone: seen.tone,
        facts: facts,
        fresh: 'Cloud over the pads · ' + (day ? 'daylight' : 'after dark')
      });
    }).catch(function () { fail('The launch list or the cloud forecast did not load.'); });
  }
  boot();
})();
