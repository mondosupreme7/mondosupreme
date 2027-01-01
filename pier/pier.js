/* Pier Lines. The bite follows today's Trident Pier tide. */
(function () {
  'use strict';
  var TZ = 'America/New_York';
  var BEST_KEY = 'mondosupreme.pier.best';
  var FISH = [
    { name: 'Whiting', color: '#e7d7b1' },
    { name: 'Black drum', color: '#4b5563' },
    { name: 'Sheepshead', color: '#d6d3d1' },
    { name: 'Hardhead catfish', color: '#78716c' },
    { name: 'Pinfish', color: '#fbbf24' }
  ];

  function $(id) { return document.getElementById(id); }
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
  function clock(ms) {
    return new Intl.DateTimeFormat('en-US', { timeZone: TZ, hour: 'numeric', minute: '2-digit' }).format(new Date(ms));
  }
  function readBest() {
    try { return Number(localStorage.getItem(BEST_KEY)) || 0; } catch (e) { return 0; }
  }
  function writeBest(n) {
    try { localStorage.setItem(BEST_KEY, String(n)); } catch (e) {}
  }

  var canvas = $('screen');
  var ctx = canvas.getContext('2d');
  var tide = null;
  var mode = 'idle';
  var string = 0;
  var best = readBest();
  var bobX = 160;
  var biteAt = 0;
  var biteFor = 800;
  var caught = null;
  var caughtUntil = 0;
  var note = 'Cast when you are ready. Set the hook when the bobber dips.';

  function tideState(rows) {
    var now = Date.now();
    var points = (rows || []).map(function (row) {
      return { t: etMs(row.t), type: row.type, v: Number(row.v) };
    }).filter(function (point) { return point.t; }).sort(function (a, b) { return a.t - b.t; });
    var prev = null;
    var next = null;
    var i;
    for (i = 0; i < points.length; i++) {
      if (points[i].t <= now) prev = points[i];
      else if (!next) next = points[i];
    }
    if (!prev || !next) return null;
    var span = Math.max(1, next.t - prev.t);
    var along = (now - prev.t) / span;
    var rising = next.type === 'H';
    var level = rising ? along : 1 - along;
    var turn = (next.t - now) < 45 * 60000 || (now - prev.t) < 20 * 60000;
    return {
      level: Math.max(0, Math.min(1, level)),
      turn: turn,
      rising: rising,
      label: turn ? 'The turn' : (rising ? 'Rising' : 'Falling'),
      next: (next.type === 'H' ? 'High ' : 'Low ') + clock(next.t)
    };
  }
  function say(text) {
    note = text;
    var node = $('pierSay');
    if (node) node.textContent = text;
  }
  function paintScore() {
    var node = $('pierScore');
    if (node) node.textContent = 'String ' + string + ' · Best ' + best;
  }
  function buttonLabel() {
    var button = $('cast');
    if (!button) return;
    if (mode === 'bite') {
      button.disabled = false;
      button.textContent = 'Set the hook';
    } else if (mode === 'wait') {
      button.disabled = true;
      button.textContent = 'Wait for the dip';
    } else {
      button.disabled = false;
      button.textContent = 'Cast';
    }
  }
  function cast() {
    if (mode === 'wait') return;
    if (mode === 'bite') {
      var fish = FISH[Math.floor(Math.random() * FISH.length)];
      caught = fish;
      caughtUntil = performance.now() + 1600;
      string += 1;
      if (string > best) { best = string; writeBest(best); }
      mode = 'idle';
      say(fish.name + '. String of ' + string + '.');
      paintScore();
      buttonLabel();
      return;
    }
    bobX = 70 + Math.random() * 180;
    var wait = tide && tide.turn ? 500 + Math.random() * 900 : 1400 + Math.random() * 2400;
    biteAt = performance.now() + wait;
    biteFor = tide && tide.turn ? 700 : 820;
    mode = 'wait';
    say(tide && tide.turn ? 'The turn. It should not take long.' : 'Line is out. Wait for the dip.');
    buttonLabel();
  }
  function tick(now) {
    if (mode === 'wait' && now >= biteAt) {
      mode = 'bite';
      say('The bobber dipped. Set the hook.');
      buttonLabel();
    } else if (mode === 'bite' && now > biteAt + biteFor) {
      mode = 'idle';
      string = 0;
      say('It took the bait. The string starts over.');
      buttonLabel();
    }
    draw(now);
    requestAnimationFrame(tick);
  }
  function draw(now) {
    var w = canvas.width;
    var h = canvas.height;
    var level = tide ? tide.level : 0.45;
    var waterY = Math.round(168 - level * 36);
    var g = ctx.createLinearGradient(0, 0, 0, waterY);
    g.addColorStop(0, '#1e3a5f');
    g.addColorStop(1, '#f3d7a1');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, waterY);
    ctx.fillStyle = '#fde68a';
    ctx.beginPath();
    ctx.arc(250, 54, 16, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#0c4a6e';
    ctx.fillRect(0, waterY, w, h - waterY);
    ctx.fillStyle = 'rgba(8,47,73,.35)';
    var band;
    for (band = waterY + 4; band < h; band += 6) ctx.fillRect(0, band, w, 1);
    ctx.fillStyle = 'rgba(255,255,255,.35)';
    ctx.fillRect(40, waterY, 240, 2);
    var posts = [36, 110, 184, 258];
    ctx.fillStyle = '#6b4423';
    posts.forEach(function (x) { ctx.fillRect(x, waterY + 8, 10, h - waterY - 28); });
    ctx.fillStyle = '#8a5a32';
    posts.forEach(function (x) { ctx.fillRect(x, waterY + 8, 3, h - waterY - 28); });
    ctx.fillStyle = '#a16207';
    ctx.fillRect(0, h - 36, w, 36);
    ctx.fillStyle = '#713f12';
    var plank;
    for (plank = h - 30; plank < h; plank += 8) ctx.fillRect(0, plank, w, 2);
    if (mode === 'wait' || mode === 'bite') {
      ctx.strokeStyle = '#e7e5e4';
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(w / 2, h - 36);
      ctx.lineTo(bobX, waterY + 8);
      ctx.stroke();
      var dip = mode === 'bite' ? 8 : Math.sin(now / 400) * 2;
      ctx.fillStyle = '#ef4444';
      ctx.fillRect(bobX - 5, waterY + 2 + dip, 10, 6);
      ctx.fillStyle = '#f8fafc';
      ctx.fillRect(bobX - 5, waterY + 8 + dip, 10, 5);
    }
    if (caught && now < caughtUntil) {
      ctx.fillStyle = caught.color;
      ctx.beginPath();
      ctx.ellipse(bobX, waterY + 28, 16, 7, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#0f172a';
      ctx.fillRect(bobX + 8, waterY + 26, 2, 2);
      ctx.fillStyle = 'rgba(255,255,255,.45)';
      ctx.fillRect(bobX - 8, waterY + 24, 4, 2);
    }
  }
  function boot() {
    var year = $('yr');
    if (year) year.textContent = String(new Date().getFullYear());
    paintScore();
    say(note);
    buttonLabel();
    var button = $('cast');
    if (button) button.addEventListener('click', cast);
    canvas.addEventListener('pointerdown', function (event) {
      if (mode === 'bite') cast();
      event.preventDefault();
    });
    var url = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?station=8721604&product=predictions&datum=MLLW&time_zone=lst_ldt&units=english&interval=hilo&format=json&begin_date=' + ymd(new Date()) + '&range=48';
    (window.MONDO_TIDE ? window.MONDO_TIDE.get(url) : fetch(url).then(function (res) { return res.ok ? res.json() : {}; })).then(function (data) {
      tide = tideState(data.predictions);
      var line = $('pierTide');
      if (!line) return;
      if (!tide) line.textContent = 'The tide did not load. The bite is a guess.';
      else line.textContent = tide.label + ' · next ' + tide.next + (tide.turn ? '. The turn bites faster.' : '. A moving tide.');
    }).catch(function () {
      var line = $('pierTide');
      if (line) line.textContent = 'The tide did not load. The bite is a guess.';
    });
    requestAnimationFrame(tick);
  }
  boot();
})();
