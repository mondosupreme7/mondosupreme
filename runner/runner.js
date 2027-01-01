/* Reedline page: input, canvas, scores. Physics live in reedline.js. */
(function () {
  'use strict';

  var R = window.Reedline;
  var KEY = 'mondosupreme.runner.v1';
  var W = R.W;
  var H = R.H;
  var GROUND = R.GROUND;
  var PLAYER_X = R.PLAYER_X;

  var screen = document.getElementById('screen');
  var stage = document.getElementById('stage');
  var hud = document.getElementById('hud');
  var status = document.getElementById('status');
  var titleCard = document.getElementById('title');
  var pausedCard = document.getElementById('paused');
  var overCard = document.getElementById('over');
  var pauseBtn = document.getElementById('pauseBtn');
  var muteBtn = document.getElementById('muteBtn');
  var tapHint = document.getElementById('tapHint');
  var breeze = document.getElementById('breeze');
  var breezeBar = document.getElementById('breezeBar');
  var dailyMeta = document.getElementById('dailyMeta');
  var endlessMeta = document.getElementById('endlessMeta');
  var overScore = document.getElementById('overScore');
  var overMeta = document.getElementById('overMeta');

  var reduceMq = window.matchMedia('(prefers-reduced-motion: reduce)');
  var reduce = reduceMq.matches;
  var store = load();
  var phase = 'title';
  var mode = 'daily';
  var seed = 0;
  var run = null;
  var holding = false;
  var tapLatch = false;
  var keyHold = false;
  var pointers = {};
  var last = 0;
  var previousBest = 0;
  var starCache = {};
  var announced = '';
  var squashUntil = 0;
  var squashKind = 0;
  var FEEL_MS = 120;
  var JUMP_BURST = { n: 3, color: '#b7fff0', speed: 34, life: 0.18, gravity: 48, size: 2 };
  var LAND_BURST = { n: 3, color: '#c4a574', speed: 30, life: 0.18, gravity: 70, size: 2 };
  var CHAIN_LAND_BURST = { n: 6, color: '#ffd98a', speed: 42, life: 0.22, gravity: 54, size: 2 };
  var chainPopUntil = 0;
  var COIN_BURST = { n: 3, color: '#ffd15c', speed: 38, life: 0.18, gravity: 16, size: 2 };
  var RIBBON_N = 14;
  var ribbonDist = new Float32Array(RIBBON_N);
  var ribbonY = new Float32Array(RIBBON_N);
  var ribbonSX = new Float32Array(RIBBON_N);
  var ribbonHead = 0;
  var ribbonCount = 0;
  var freezeUntil = 0;
  var RIBBON_GLOW = 'rgba(255, 193, 77, 0.28)';
  var RIBBON_BODY = 'rgba(255, 214, 120, 0.72)';
  var RIBBON_HEAD = 'rgba(255, 236, 180, 0.95)';
  var dprApi = window.MONDO_FPS_DPR || null;
  var forcedDpr = null;
  var dprAdapt = null;
  try {
    forcedDpr = dprApi && dprApi.clampForcedDpr(new URLSearchParams(location.search).get('dpr'));
    if (forcedDpr != null) forcedDpr = Math.min(forcedDpr, 2);
  } catch (e) {
    forcedDpr = null;
  }
  if (dprApi && dprApi.createDprAdapter) {
    dprAdapt = dprApi.createDprAdapter({
      deviceDpr: window.devicePixelRatio || 1,
      forced: forcedDpr
    });
  }

  function $(id) { return document.getElementById(id); }
  function juice() { return window.MONDO_JUICE || null; }
  function reduced() { return reduce; }

  function load() {
    var data = { bestDaily: 0, bestEndless: 0, day: '', tries: 0, sound: false };
    try {
      var raw = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (raw && typeof raw === 'object') {
        data.bestDaily = Math.max(0, raw.bestDaily | 0);
        data.bestEndless = Math.max(0, raw.bestEndless | 0);
        data.day = typeof raw.day === 'string' ? raw.day : '';
        data.tries = Math.max(0, raw.tries | 0);
        data.sound = !!raw.sound;
      }
    } catch (e) { /* private mode or bad JSON */ }
    return data;
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (e) { /* private mode */ }
  }
  function rollDay() {
    var stamp = R.dailyStamp(new Date());
    if (store.day !== stamp) {
      store.day = stamp;
      store.tries = 0;
      save();
    }
    return stamp;
  }
  function bestKey() { return mode === 'daily' ? 'bestDaily' : 'bestEndless'; }
  function noteScore() {
    if (!run) return;
    if (run.score > store[bestKey()]) {
      store[bestKey()] = run.score;
      save();
    }
  }
  function comma(n) {
    var s = String(Math.max(0, n | 0));
    return s.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }
  function prettyStamp(stamp) {
    var parts = String(stamp || '').split('-');
    var months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    var month = months[(Number(parts[1]) || 1) - 1] || '';
    return month + ' ' + (Number(parts[2]) || '') + ' UTC';
  }
  function announce(text) {
    if (!text || text === announced) return;
    announced = text;
    status.textContent = text;
  }
  function blip(name, opts) {
    if (!store.sound) return;
    var kit = juice();
    if (!kit || kit.siteMuted && kit.siteMuted()) return;
    kit.play(name, opts);
  }
  function paintMute() {
    var on = !!store.sound;
    muteBtn.textContent = on ? 'Mute' : 'Sound';
    muteBtn.setAttribute('aria-pressed', on ? 'true' : 'false');
    muteBtn.setAttribute('aria-label', on ? 'Mute sound' : 'Turn sound on');
  }
  function paintMeta() {
    var stamp = rollDay();
    dailyMeta.textContent = prettyStamp(stamp) + ' · best ' + comma(store.bestDaily) + ' · tries today ' + store.tries;
    endlessMeta.textContent = 'Best ' + comma(store.bestEndless) + ' · a new course each run';
  }
  function paintHud() {
    if (!run || phase === 'title') {
      hud.textContent = 'Best daily ' + comma(store.bestDaily) + ' · best endless ' + comma(store.bestEndless);
      breeze.hidden = true;
      return;
    }
    var label = mode === 'daily' ? 'Daily' : 'Endless';
    var coinWord = run.coins === 1 ? 'coin' : 'coins';
    hud.textContent = 'Score ' + comma(run.score) + ' · ' + run.coins + ' ' + coinWord + ' · ' + label;
    if (run.t < R.CHECKPOINT) {
      breeze.hidden = false;
      breezeBar.style.width = Math.max(0, Math.min(100, (run.t / R.CHECKPOINT) * 100)) + '%';
    } else {
      breeze.hidden = false;
      breezeBar.style.width = '100%';
    }
  }
  function show(which) {
    phase = which;
    titleCard.hidden = which !== 'title';
    pausedCard.hidden = which !== 'paused';
    overCard.hidden = which !== 'over';
    pauseBtn.hidden = which !== 'play';
    tapHint.hidden = which !== 'play';
    if (which === 'title') paintMeta();
    paintHud();
  }

  function currentDpr() {
    if (dprAdapt) return dprAdapt.dpr();
    if (forcedDpr != null) return forcedDpr;
    return Math.min(window.devicePixelRatio || 1, 2);
  }
  function fitCanvas() {
    var dpr = currentDpr();
    var availW = stage.clientWidth;
    var availH = stage.clientHeight;
    if (availW < 8 || availH < 8) return null;
    var scale = Math.min(availW / W, availH / H);
    var cssW = Math.max(1, Math.floor(W * scale));
    var cssH = Math.max(1, Math.floor(H * scale));
    if (cssW / W < cssH / H) cssH = Math.max(1, Math.round(cssW * H / W));
    else cssW = Math.max(1, Math.round(cssH * W / H));
    if (cssW > availW) {
      cssW = Math.max(1, Math.floor(availW));
      cssH = Math.max(1, Math.floor(cssW * H / W));
    }
    if (cssH > availH) {
      cssH = Math.max(1, Math.floor(availH));
      cssW = Math.max(1, Math.floor(cssH * W / H));
    }
    if (screen._cssW !== cssW || screen._cssH !== cssH || screen._dpr !== dpr) {
      screen._cssW = cssW;
      screen._cssH = cssH;
      screen._dpr = dpr;
      screen.style.width = cssW + 'px';
      screen.style.height = cssH + 'px';
      screen.width = Math.max(1, Math.round(cssW * dpr));
      screen.height = Math.max(1, Math.round(cssH * dpr));
    }
    var ctx = screen.getContext('2d');
    ctx.setTransform(screen.width / W, 0, 0, screen.height / H, 0, 0);
    ctx.imageSmoothingEnabled = true;
    return ctx;
  }

  function rngOf(seed) {
    var a = seed >>> 0;
    return function () {
      a |= 0;
      a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function starsFor(id) {
    if (starCache[id]) return starCache[id];
    var rng = rngOf((id ^ 0x51ed27) >>> 0);
    var list = [];
    var i;
    for (i = 0; i < 32; i++) {
      list.push({ x: rng() * W, y: rng() * (GROUND - 40), r: rng() > 0.8 ? 1.4 : 0.8 });
    }
    starCache[id] = list;
    return list;
  }
  function roundRect(ctx, x, y, w, h, r) {
    var rr = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rr, y);
    ctx.arcTo(x + w, y, x + w, y + h, rr);
    ctx.arcTo(x + w, y + h, x, y + h, rr);
    ctx.arcTo(x, y + h, x, y, rr);
    ctx.arcTo(x, y, x + w, y, rr);
    ctx.closePath();
  }
  function drawSky(ctx, distance, id, now) {
    var sky = ctx.createLinearGradient(0, 0, 0, GROUND);
    sky.addColorStop(0, '#071018');
    sky.addColorStop(0.62, '#123844');
    sky.addColorStop(1, '#1b463c');
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#f6e7c1';
    ctx.beginPath();
    ctx.arc(198, 68, 16, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#e7d3a4';
    ctx.beginPath();
    ctx.arc(192, 64, 3, 0, Math.PI * 2);
    ctx.fill();
    var stars = starsFor(id);
    var drift = reduced() ? 0 : (distance * 0.04) % W;
    var i, star;
    ctx.fillStyle = '#f8fafc';
    for (i = 0; i < stars.length; i++) {
      star = stars[i];
      var sx = star.x - drift;
      if (sx < 0) sx += W;
      ctx.fillRect(sx, star.y, star.r, star.r);
    }
    drawReeds(ctx, distance, 0.18, '#0c2c28', GROUND - 8, 46, 28, 70);
    drawReeds(ctx, distance, 0.38, '#14382f', GROUND - 4, 34, 16, 40);
    if (!reduced() && (!run || run.t < R.CHECKPOINT)) {
      ctx.strokeStyle = 'rgba(186, 230, 214, 0.35)';
      ctx.lineWidth = 1;
      var gust = (now / 280) % (W + 40);
      for (i = 0; i < 4; i++) {
        var gx = (gust + i * 70) % (W + 30) - 20;
        ctx.beginPath();
        ctx.moveTo(gx, 150 + i * 28);
        ctx.lineTo(gx - 18, 150 + i * 28);
        ctx.stroke();
      }
    }
  }
  function drawReeds(ctx, distance, speed, color, base, step, hMin, hMax) {
    ctx.fillStyle = color;
    var offset = (distance * speed) % step;
    var x = -offset - step;
    var n = 0;
    while (x < W + step && n < 40) {
      var h = hMin + ((n * 17) % (hMax - hMin));
      ctx.fillRect(x, base - h, 2, h);
      ctx.fillRect(x - 1, base - h - 3, 4, 3);
      if (n % 3 === 0) ctx.fillRect(x + 4, base - h * 0.7, 2, h * 0.7);
      x += step;
      n += 1;
    }
  }
  function drawGround(ctx) {
    ctx.fillStyle = '#2f6a45';
    ctx.fillRect(0, GROUND - 4, W, 6);
    ctx.fillStyle = '#1a140e';
    ctx.fillRect(0, GROUND + 2, W, H - GROUND);
    ctx.fillStyle = '#243028';
    ctx.fillRect(0, GROUND + 2, W, 10);
  }
  function pushRibbon(distance, feetY) {
    if (reduced()) return;
    ribbonDist[ribbonHead] = distance;
    ribbonY[ribbonHead] = feetY - 12;
    ribbonHead = (ribbonHead + 1) % RIBBON_N;
    if (ribbonCount < RIBBON_N) ribbonCount += 1;
  }
  function strokeRibbon(ctx, from, to) {
    var i;
    if (to - from < 1) return;
    ctx.beginPath();
    ctx.moveTo(ribbonSX[from], ribbonY[ribbonIndex(from)]);
    for (i = from + 1; i <= to; i++) {
      ctx.lineTo(ribbonSX[i], ribbonY[ribbonIndex(i)]);
    }
    ctx.stroke();
  }
  function ribbonIndex(i) {
    var idx = ribbonHead - ribbonCount + i;
    if (idx < 0) idx += RIBBON_N;
    return idx;
  }
  function drawRibbon(ctx, distance) {
    var i, idx, headFrom;
    if (reduced() || ribbonCount < 2) return;
    for (i = 0; i < ribbonCount; i++) {
      idx = ribbonIndex(i);
      ribbonSX[i] = PLAYER_X + 10 - (distance - ribbonDist[idx]);
    }
    ctx.save();
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.globalCompositeOperation = 'lighter';
    ctx.strokeStyle = RIBBON_GLOW;
    ctx.lineWidth = 8;
    strokeRibbon(ctx, 0, ribbonCount - 1);
    ctx.globalCompositeOperation = 'source-over';
    ctx.strokeStyle = RIBBON_BODY;
    ctx.lineWidth = 4;
    strokeRibbon(ctx, 0, ribbonCount - 1);
    headFrom = ribbonCount > 6 ? ribbonCount - 6 : 0;
    ctx.strokeStyle = RIBBON_HEAD;
    ctx.lineWidth = 5.5;
    strokeRibbon(ctx, headFrom, ribbonCount - 1);
    ctx.restore();
  }
  function drawBeetle(ctx, feetY, phase, vy, now) {
    var x = PLAYER_X;
    var lift = GROUND - feetY;
    var sx = 1.28;
    var sy = 1.28;
    var k;
    if (run) drawRibbon(ctx, run.distance);
    ctx.fillStyle = 'rgba(0, 0, 0, 0.28)';
    ctx.fillRect(x + 5, GROUND - 2, 12 + Math.min(8, lift * 0.05), 2);
    if (!reduced() && squashUntil > now) {
      k = (squashUntil - now) / FEEL_MS;
      if (k > 1) k = 1;
      if (squashKind === 1) {
        sx = 1.28 * (1 - 0.10 * k);
        sy = 1.28 * (1 + 0.14 * k);
      } else if (squashKind === 2) {
        sx = 1.28 * (1 + 0.14 * k);
        sy = 1.28 * (1 - 0.12 * k);
      }
    }
    ctx.save();
    ctx.translate(x + 10, feetY - 14);
    ctx.scale(sx, sy);
    ctx.translate(-(x + 10), -(feetY - 14));
    var swing = reduced() ? 0 : Math.sin(phase) * (vy === 0 ? 4 : 1.5);
    ctx.strokeStyle = '#b7fff0';
    ctx.lineWidth = 1.5;
    var i;
    for (i = 0; i < 3; i++) {
      ctx.beginPath();
      ctx.moveTo(x + 4 + i * 4, feetY - 8);
      ctx.lineTo(x + swing + i * 5, feetY - 1);
      ctx.stroke();
    }
    ctx.fillStyle = '#0f3f38';
    roundRect(ctx, x + 2, feetY - 26, 16, 16, 6);
    ctx.fill();
    ctx.fillStyle = '#1f8f78';
    roundRect(ctx, x + 3, feetY - 25, 14, 9, 5);
    ctx.fill();
    var glow = reduced() ? '#ffc14d' : (Math.sin(now / 180) > 0 ? '#ffc14d' : '#ffd98a');
    if (!reduced()) {
      ctx.fillStyle = 'rgba(255, 193, 77, 0.28)';
      ctx.beginPath();
      ctx.arc(x + 10, feetY - 12, 8, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.fillStyle = glow;
    ctx.beginPath();
    ctx.arc(x + 10, feetY - 12, 4.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#fff6d4';
    ctx.beginPath();
    ctx.arc(x + 9, feetY - 13, 1.6, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#08332e';
    ctx.beginPath();
    ctx.arc(x + 16, feetY - 20, 3.4, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#f8fafc';
    ctx.fillRect(x + 16, feetY - 22, 2, 2);
    ctx.strokeStyle = '#9ff3df';
    ctx.beginPath();
    ctx.moveTo(x + 16, feetY - 23);
    ctx.lineTo(x + 21, feetY - 31);
    ctx.moveTo(x + 14, feetY - 23);
    ctx.lineTo(x + 12, feetY - 31);
    ctx.stroke();
    ctx.restore();
  }
  function drawObstacle(ctx, o, sx) {
    var base = GROUND;
    if (o.kind === 'moth') {
      var my = base - o.lift - o.h;
      ctx.fillStyle = '#d7c4ff';
      ctx.beginPath();
      ctx.ellipse(sx + o.w / 2, my + 6, o.w / 2, 4, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#6d28d9';
      ctx.fillRect(sx + o.w / 2 - 2, my + 3, 4, 6);
      return;
    }
    var top = base - o.h;
    if (o.kind === 'crate') {
      ctx.fillStyle = '#6b3a22';
      ctx.fillRect(sx, top, o.w, o.h);
      ctx.strokeStyle = '#e7c4a2';
      ctx.lineWidth = 1;
      ctx.strokeRect(sx + 1.5, top + 1.5, o.w - 3, o.h - 3);
      ctx.beginPath();
      ctx.moveTo(sx + 2, top + 2);
      ctx.lineTo(sx + o.w - 2, top + o.h - 2);
      ctx.moveTo(sx + o.w - 2, top + 2);
      ctx.lineTo(sx + 2, top + o.h - 2);
      ctx.stroke();
      return;
    }
    if (o.kind === 'reed') {
      ctx.fillStyle = '#3d8f55';
      var b;
      for (b = 0; b < 3; b++) {
        ctx.fillRect(sx + b * (o.w / 3), top + (b === 1 ? 0 : 3), 3, o.h - (b === 1 ? 0 : 3));
      }
      return;
    }
    ctx.fillStyle = '#5a301c';
    ctx.fillRect(sx, top, o.w, o.h);
    ctx.fillStyle = '#c4a574';
    ctx.fillRect(sx, top, o.w, 4);
    ctx.fillStyle = '#8a5336';
    ctx.fillRect(sx + 2, top + 6, Math.max(2, o.w - 4), 2);
  }
  function drawCoin(ctx, coin, sx, now) {
    var y = GROUND - coin.y;
    var spin = reduced() ? 5 : Math.max(1.5, Math.abs(Math.sin(now / 220 + coin.x)) * 6);
    ctx.fillStyle = '#b45309';
    ctx.beginPath();
    ctx.ellipse(sx, y, spin, 6, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#ffd15c';
    ctx.beginPath();
    ctx.ellipse(sx, y, spin * 0.7, 4, 0, 0, Math.PI * 2);
    ctx.fill();
  }
  function drawGate(ctx, distance, lit) {
    var gx = PLAYER_X + (R.distanceAt(R.CHECKPOINT) + 28 - distance);
    if (gx < -30 || gx > W + 30) return;
    ctx.fillStyle = '#3a2a1c';
    ctx.fillRect(gx, GROUND - 78, 4, 78);
    ctx.fillStyle = lit ? '#ffd98a' : '#8a7344';
    ctx.beginPath();
    ctx.arc(gx + 2, GROUND - 84, lit ? 8 : 6, 0, Math.PI * 2);
    ctx.fill();
    if (lit && !reduced()) {
      ctx.fillStyle = 'rgba(255, 217, 138, 0.25)';
      ctx.beginPath();
      ctx.arc(gx + 2, GROUND - 84, 16, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  function draw() {
    var ctx = fitCanvas();
    if (!ctx) return;
    var kit = juice();
    var shake = kit ? kit.shakeOffset() : { x: 0, y: 0 };
    if (reduced()) shake = { x: 0, y: 0 };
    ctx.save();
    ctx.translate(shake.x, shake.y);
    var now = performance.now();
    var active = run && phase !== 'title';
    var distance = active ? run.distance : (reduced() ? 0 : now / 25);
    var id = active ? run.seed : 1;
    drawSky(ctx, distance, id, now);
    drawGround(ctx);
    if (active) {
      var i, o, sx;
      for (i = 0; i < run.coinList.length; i++) {
        o = run.coinList[i];
        if (o.taken) continue;
        sx = PLAYER_X + (o.x - run.distance);
        if (sx < -16 || sx > W + 16) continue;
        drawCoin(ctx, o, sx, now);
      }
      for (i = 0; i < run.obstacles.length; i++) {
        o = run.obstacles[i];
        sx = PLAYER_X + (o.x - run.distance);
        if (sx < -40 || sx > W + 40) continue;
        drawObstacle(ctx, o, sx);
      }
      drawGate(ctx, run.distance, !!run.checkpoint);
      drawBeetle(ctx, GROUND - run.height, run.distance * 0.45, run.vy, now);
      drawChain(ctx, now);
    } else {
      drawBeetle(ctx, GROUND, distance * 0.45, 0, now);
    }
    if (kit && !reduced()) kit.drawParticles(ctx);
    ctx.restore();
  }

  function randomSeed() {
    try {
      var buf = new Uint32Array(1);
      crypto.getRandomValues(buf);
      return buf[0];
    } catch (e) {
      return (Math.random() * 4294967296) >>> 0;
    }
  }
  function start(nextMode) {
    mode = nextMode === 'endless' ? 'endless' : 'daily';
    if (mode === 'daily') {
      rollDay();
      store.tries += 1;
      save();
      seed = R.dailySeed(new Date());
    } else {
      seed = randomSeed();
    }
    run = R.createRun(seed);
    previousBest = store[bestKey()];
    holding = false;
    tapLatch = false;
    keyHold = false;
    pointers = {};
    last = 0;
    resetFeel();
    show('play');
    paintMeta();
    var label = mode === 'daily' ? 'Daily run ' + store.tries : 'Endless run';
    announce(label + '. Tap to hop.');
    blip('launch', { pitch: 480, dur: 0.07 });
    var kit = juice();
    if (kit) kit.unlock();
    try { screen.focus({ preventScroll: true }); } catch (e) { screen.focus(); }
  }
  function pauseGame() {
    if (phase !== 'play') return;
    holding = false;
    tapLatch = false;
    keyHold = false;
    pointers = {};
    show('paused');
    announce('Paused');
  }
  function resumeGame() {
    if (phase !== 'paused' || !run || run.dead) return;
    last = 0;
    show('play');
    announce('Running');
    try { screen.focus({ preventScroll: true }); } catch (e) { screen.focus(); }
  }
  function finish(reason, soft) {
    if (!run || phase === 'over') return;
    noteScore();
    var fresh = run.score > previousBest && run.score > 0;
    overScore.textContent = (fresh ? 'New best · ' : 'Score ') + comma(run.score);
    var bits = [];
    bits.push(mode === 'daily' ? 'Daily · ' + prettyStamp(store.day) : 'Endless seed ' + seed);
    bits.push(run.checkpoint ? 'Passed the lantern' : 'Before the lantern');
    if (run.chainBonus) bits.push('Chain bonus ' + comma(run.chainBonus));
    bits.push('Best ' + comma(store[bestKey()]));
    if (mode === 'daily') bits.push('Try ' + store.tries);
    overMeta.textContent = bits.join(' · ');
    show('over');
    announce((fresh ? 'New best. ' : '') + 'Score ' + comma(run.score) + '. ' + reason);
    if (!soft && !reduced()) {
      var kit = juice();
      if (kit) {
        kit.shake(3, 140);
        kit.hitstop(45);
      }
      freezeUntil = performance.now() + 45;
    }
    if (!soft) blip('hurt', { pitch: 110, dur: 0.16 });
  }
  function onCheckpoint() {
    announce('First lantern. The breeze starts to thin.');
    blip('win', { pitch: 660, dur: 0.12 });
    var kit = juice();
    if (kit && !reduced()) kit.burst(PLAYER_X + 20, GROUND - 90, { n: 10, color: ['#ffd98a', '#fff6d4', '#fbbf24'], speed: 50, life: 0.45, gravity: 20, size: 2 });
  }
  function feelBurst(x, y, opts) {
    var kit;
    if (reduced()) return;
    kit = juice();
    if (kit) kit.burst(x, y, opts);
  }
  function feelJump() {
    if (!reduced()) {
      squashKind = 1;
      squashUntil = performance.now() + FEEL_MS;
    }
    feelBurst(PLAYER_X + 10, GROUND - (run ? run.height : 0), JUMP_BURST);
  }
  function feelLand() {
    if (!reduced()) {
      squashKind = 2;
      squashUntil = performance.now() + FEEL_MS;
    }
    feelBurst(PLAYER_X + 10, GROUND - 2, LAND_BURST);
    if (run && (run.lastChain | 0) >= 3) {
      blip('win', { pitch: 784, dur: 0.1 });
      feelBurst(PLAYER_X + 10, GROUND - 2, CHAIN_LAND_BURST);
    } else if (run && (run.lastBank | 0) > 0) {
      blip('win', { pitch: 659, dur: 0.08 });
    }
  }
  function feelChainCoin() {
    var n = run ? (run.chain | 0) : 1;
    blip('coin', { pitch: 880 + Math.max(0, n - 1) * 60, dur: 0.05 });
    feelCoin();
    if (!reduced() && n >= 2) chainPopUntil = performance.now() + 140;
  }
  function drawChain(ctx, now) {
    var n, x, y, scale;
    if (!run || (run.chain | 0) < 2) return;
    n = run.chain | 0;
    x = PLAYER_X + 30;
    y = GROUND - run.height - 34;
    if (y < 16) y = 16;
    if (y > GROUND - 52) y = GROUND - 52;
    if (x > W - 28) x = W - 28;
    scale = 1;
    if (!reduced() && chainPopUntil > now) scale = 1 + 0.18 * ((chainPopUntil - now) / 140);
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(scale, scale);
    ctx.font = '700 12px "JetBrains Mono", ui-monospace, monospace';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#1a140e';
    ctx.fillText('×' + n, 1, 1);
    ctx.fillStyle = '#fff6d4';
    ctx.fillText('×' + n, 0, 0);
    ctx.restore();
  }
  function feelCoin() {
    var feet = run ? run.height : 0;
    feelBurst(PLAYER_X + 10, GROUND - feet - 12, COIN_BURST);
  }
  function resetFeel() {
    squashUntil = 0;
    squashKind = 0;
    ribbonHead = 0;
    ribbonCount = 0;
    freezeUntil = 0;
    chainPopUntil = 0;
  }

  function frame(now) {
    if (!last) last = now;
    var dt = (now - last) / 1000;
    last = now;
    if (dprAdapt) dprAdapt.noteFrame(dt * 1000, now);
    if (document.hidden && phase === 'play') pauseGame();
    if (phase === 'play' && run && !run.dead && !document.hidden) {
      var hadGate = run.checkpoint;
      var coins = run.coins;
      var jumps = run.jumped || 0;
      var airborne = run.height > 0.0001;
      var banked = run.chainBonus | 0;
      R.step(run, dt, holding || tapLatch);
      tapLatch = false;
      if ((run.jumped || 0) > jumps) {
        blip('launch', { pitch: 520, dur: 0.05 });
        feelJump();
      }
      if (airborne && run.height <= 0.0001 && !run.dead) feelLand();
      if (run.coins > coins) feelChainCoin();
      if ((run.chainBonus | 0) > banked && !(airborne && run.height <= 0.0001)) {
        blip('win', { pitch: (run.lastChain | 0) >= 3 ? 784 : 659, dur: 0.08 });
      }
      if (!hadGate && run.checkpoint) onCheckpoint();
      noteScore();
      if (run.t > 4.2 || (run.jumped || 0) > 0) tapHint.hidden = true;
      if (run.dead) finish('Hit a ' + (run.deathKind || 'reed') + '.');
      else pushRibbon(run.distance, GROUND - run.height);
      paintHud();
    }
    if (freezeUntil && now < freezeUntil && !reduced()) {
      requestAnimationFrame(frame);
      return;
    }
    freezeUntil = 0;
    var kit = juice();
    if (kit && !reduced()) kit.stepParticles(dt > 0.05 ? 0.05 : dt);
    draw();
    requestAnimationFrame(frame);
  }

  function controlTarget(target) {
    return target && target.closest && target.closest('button, a, input, label, .overlay');
  }
  function syncHold() {
    var down = keyHold;
    var id;
    for (id in pointers) if (pointers[id]) down = true;
    holding = down;
  }
  document.addEventListener('pointerdown', function (e) {
    if (controlTarget(e.target)) return;
    if (phase !== 'play') return;
    tapLatch = true;
    pointers[e.pointerId] = true;
    syncHold();
    var kit = juice();
    if (kit) kit.unlock();
  });
  function releasePointer(e) {
    if (e && e.pointerId != null) delete pointers[e.pointerId];
    syncHold();
  }
  document.addEventListener('pointerup', releasePointer);
  document.addEventListener('pointercancel', releasePointer);
  document.addEventListener('keydown', function (e) {
    var tag = e.target && e.target.tagName;
    var onControl = tag === 'BUTTON' || tag === 'A' || tag === 'INPUT';
    if ((e.key === 'm' || e.key === 'M') && !onControl) {
      store.sound = !store.sound;
      save();
      paintMute();
      return;
    }
    if (phase === 'play' && (e.key === 'Escape' || e.key === 'p' || e.key === 'P')) {
      e.preventDefault();
      pauseGame();
      return;
    }
    if (phase !== 'play' || onControl) return;
    if (e.key === ' ' || e.key === 'Spacebar' || e.key === 'ArrowUp' || e.key === 'w' || e.key === 'W' || e.key === 'k' || e.key === 'K') {
      e.preventDefault();
      if (!e.repeat) {
        tapLatch = true;
        keyHold = true;
        syncHold();
      }
    }
  });
  document.addEventListener('keyup', function (e) {
    if (e.key === ' ' || e.key === 'Spacebar' || e.key === 'ArrowUp' || e.key === 'w' || e.key === 'W' || e.key === 'k' || e.key === 'K') {
      keyHold = false;
      syncHold();
    }
  });
  window.addEventListener('blur', function () {
    keyHold = false;
    pointers = {};
    holding = false;
    tapLatch = false;
  });
  document.addEventListener('visibilitychange', function () {
    if (document.hidden && phase === 'play') pauseGame();
  });
  document.addEventListener('touchmove', function (e) {
    if (e.target && e.target.closest && e.target.closest('.overlay')) return;
    if (e.cancelable) e.preventDefault();
  }, { passive: false });
  document.addEventListener('gesturestart', function (e) { e.preventDefault(); }, { passive: false });
  document.addEventListener('gesturechange', function (e) { e.preventDefault(); }, { passive: false });
  stage.addEventListener('contextmenu', function (e) { e.preventDefault(); });

  $('daily').addEventListener('click', function () { start('daily'); });
  $('endless').addEventListener('click', function () { start('endless'); });
  $('again').addEventListener('click', function () { start(mode); });
  $('backTitle').addEventListener('click', function () {
    run = null;
    resetFeel();
    show('title');
    announce('Choose daily or endless');
  });
  $('resume').addEventListener('click', resumeGame);
  pauseBtn.addEventListener('click', pauseGame);
  $('endRun').addEventListener('click', function () {
    if (!run) return;
    run.dead = true;
    finish('Run ended.', true);
  });
  muteBtn.addEventListener('click', function () {
    store.sound = !store.sound;
    save();
    paintMute();
    if (store.sound) blip('click', { pitch: 520, dur: 0.04 });
  });
  if (reduceMq.addEventListener) {
    reduceMq.addEventListener('change', function () { reduce = reduceMq.matches; });
  }

  var year = document.getElementById('yr');
  if (year) year.textContent = String(new Date().getFullYear());
  document.documentElement.classList.add('runner-lock');
  paintMute();
  show('title');
  announce('Reedline. Choose a daily course or an endless run.');
  if (location.hostname === 'localhost' || location.hostname === '127.0.0.1') {
    window.ReedlinePlay = {
      getRun: function () { return run; },
      getPhase: function () { return phase; },
      getMode: function () { return mode; },
      setHold: function (down) { holding = !!down; },
      getDpr: function () { return currentDpr(); },
      getDprHistory: function () { return dprAdapt ? dprAdapt.history.slice() : []; }
    };
  }
  requestAnimationFrame(frame);
})();
