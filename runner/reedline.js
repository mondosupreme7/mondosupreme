/* Reedline course and physics. Shared by the page and the beginner harness.
   The first 30 seconds are a long breeze: a tap hangs long enough that both a
   quick reaction and a slow one still clear the same stump. After the lantern
   the air thins and the run speeds up. */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.Reedline = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var W = 270;
  var H = 480;
  var GROUND = 404;
  var PLAYER_X = 78;
  var PW = 18;
  var PH = 28;
  var INSET_X = 4;
  var INSET_Y = 3;
  var HURT_W = PW - INSET_X;
  var JUMP_V = 248;
  var HOLD_SCALE = 0.48;
  var HOLD_MAX = 0.2;
  var MAX_JUMPS = 2;
  var BUFFER = 0.12;
  var SLICE = 1 / 120;
  var CHECKPOINT = 30;
  var COIN_R = 16;

  function mulberry32(seed) {
    var a = seed >>> 0;
    return function () {
      a |= 0;
      a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function speedAt(t) {
    if (t < 0) t = 0;
    if (t < CHECKPOINT) return 114 + 0.45 * t;
    var s = 127.5 + 6.5 * (t - CHECKPOINT);
    return s > 392 ? 392 : s;
  }

  function distanceAt(t) {
    if (t < 0) t = 0;
    if (t <= CHECKPOINT) return 114 * t + 0.225 * t * t;
    var d30 = 114 * CHECKPOINT + 0.225 * CHECKPOINT * CHECKPOINT;
    var u = t - CHECKPOINT;
    var capU = (392 - 127.5) / 6.5;
    if (u <= capU) return d30 + 127.5 * u + 3.25 * u * u;
    var dCap = d30 + 127.5 * capU + 3.25 * capU * capU;
    return dCap + 392 * (u - capU);
  }

  function gravityAt(t) {
    if (t < CHECKPOINT) return 256;
    var g = 256 + 34 * (t - CHECKPOINT);
    return g > 1550 ? 1550 : g;
  }

  function gapAfter(arrival, rng) {
    if (arrival < CHECKPOINT) return 2.92 + rng() * 0.62;
    var u = Math.min(1, (arrival - CHECKPOINT) / 50);
    return (2.08 - u * 0.78) + rng() * (0.42 - u * 0.16);
  }

  function quiet(arrival) {
    if (arrival >= 28.9 && arrival < 31.5) return 31.5;
    return arrival;
  }

  function dailyStamp(date) {
    var d = date || new Date();
    var y = d.getUTCFullYear();
    var m = d.getUTCMonth() + 1;
    var day = d.getUTCDate();
    var mm = (m < 10 ? '0' : '') + m;
    var dd = (day < 10 ? '0' : '') + day;
    return y + '-' + mm + '-' + dd;
  }

  function hashString(text) {
    var h = 2166136261;
    var i;
    for (i = 0; i < text.length; i++) {
      h ^= text.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function dailySeed(date) {
    return hashString('reedline:' + dailyStamp(date));
  }

  function tally(run) {
    return Math.floor(run.distance / 8) + run.coins * 10 + (run.checkpoint ? 100 : 0) + (run.chainBonus | 0);
  }

  function land(run) {
    var n = run.chain | 0;
    run.lastChain = n;
    run.lastBank = 0;
    if (!run.dead && n >= 2) {
      run.lastBank = (n - 1) * 5;
      run.chainBonus = (run.chainBonus | 0) + run.lastBank;
    }
    run.chain = 0;
    run.airborne = false;
  }

  function spawnObstacle(run, arrival) {
    var spec;
    var roll;
    var u;
    if (run.spawned === 0) {
      spec = { w: 18, h: 16, kind: 'stump', lift: 0 };
    } else if (arrival < CHECKPOINT) {
      roll = run.rngO();
      spec = {
        w: 16 + Math.floor(run.rngO() * 8),
        h: 14 + Math.floor(run.rngO() * 8),
        kind: roll < 0.42 ? 'stump' : roll < 0.76 ? 'crate' : 'reed',
        lift: 0
      };
    } else if (arrival < 37) {
      spec = {
        w: 16 + Math.floor(run.rngO() * 8),
        h: 16 + Math.floor(run.rngO() * 12),
        kind: run.rngO() < 0.55 ? 'crate' : 'stump',
        lift: 0
      };
    } else {
      roll = run.rngO();
      if (arrival > 48 && roll > 0.86) {
        spec = { w: 18, h: 12, kind: 'moth', lift: 52 + Math.floor(run.rngO() * 18) };
      } else {
        u = Math.min(1, (arrival - 37) / 42);
        spec = {
          w: 16 + Math.floor(run.rngO() * 10),
          h: 18 + Math.floor(u * 32 + run.rngO() * 8),
          kind: roll < 0.4 ? 'crate' : roll < 0.72 ? 'reed' : 'stump',
          lift: 0
        };
      }
    }
    run.obstacles.push({
      id: run.spawned,
      x: distanceAt(arrival) + HURT_W,
      w: spec.w,
      h: spec.h,
      kind: spec.kind,
      lift: spec.lift || 0,
      arrival: arrival
    });
    run.spawned += 1;
  }

  function coinBlocked(run, x, y) {
    var i, o, top;
    for (i = 0; i < run.obstacles.length; i++) {
      o = run.obstacles[i];
      top = (o.lift || 0) + o.h;
      if (x + 8 > o.x - 8 && x - 8 < o.x + o.w + 8 && y < top + 10 && y + 8 > (o.lift || 0)) return true;
    }
    return false;
  }

  function spawnCoin(run) {
    var x = run.nextCoinX;
    var high = run.rngC() > 0.72;
    var y = high ? 58 + Math.floor(run.rngC() * 18) : 16;
    if (!coinBlocked(run, x, y)) {
      run.coinList.push({ x: x, y: y, taken: false, high: high });
    }
    run.nextCoinX += 58 + Math.floor(run.rngC() * 26);
  }

  function ensureWorld(run) {
    var horizonT = run.t + 3.6;
    var guard = 0;
    var gap;
    while (run.nextArrival <= horizonT && guard < 10) {
      run.nextArrival = quiet(run.nextArrival);
      if (run.nextArrival > horizonT) break;
      spawnObstacle(run, run.nextArrival);
      gap = gapAfter(run.nextArrival, run.rngO);
      run.nextArrival = quiet(run.nextArrival + gap);
      guard += 1;
    }
    var horizonX = run.distance + W + 40;
    var guardC = 0;
    while (run.nextCoinX < horizonX && guardC < 16) {
      spawnCoin(run);
      guardC += 1;
    }
  }

  function createRun(seed) {
    var s = seed >>> 0;
    var run = {
      seed: s,
      rngO: mulberry32(s),
      rngC: mulberry32((s ^ 0x9E3779B9) >>> 0),
      t: 0,
      distance: 0,
      height: 0,
      vy: 0,
      jumpsLeft: MAX_JUMPS,
      buffer: 0,
      holdPrev: false,
      holdTime: 0,
      dead: false,
      deathKind: '',
      checkpoint: false,
      coins: 0,
      score: 0,
      chain: 0,
      chainBonus: 0,
      lastChain: 0,
      lastBank: 0,
      airborne: false,
      obstacles: [],
      coinList: [],
      nextArrival: 4.15,
      nextCoinX: 70,
      spawned: 0
    };
    ensureWorld(run);
    run.score = tally(run);
    return run;
  }

  function tryJump(run) {
    if (run.buffer <= 0) return;
    if (run.height <= 0.0001) {
      run.vy = JUMP_V;
      run.height = 0.01;
      run.jumpsLeft = MAX_JUMPS - 1;
      run.holdTime = 0;
      run.buffer = 0;
      run.jumped = (run.jumped || 0) + 1;
      return;
    }
    if (run.jumpsLeft > 0) {
      run.vy = JUMP_V * 0.94;
      run.jumpsLeft -= 1;
      run.holdTime = 0;
      run.buffer = 0;
      run.jumped = (run.jumped || 0) + 1;
    }
  }

  function collide(run) {
    if (run.ghost) return;
    var left = run.distance + INSET_X;
    var right = run.distance + HURT_W;
    var feet = run.height;
    var head = run.height + PH;
    var i, o, bottom, top;
    for (i = 0; i < run.obstacles.length; i++) {
      o = run.obstacles[i];
      if (right <= o.x || left >= o.x + o.w) continue;
      bottom = (o.lift || 0) + INSET_Y;
      top = (o.lift || 0) + o.h - INSET_Y;
      if (top < bottom) top = bottom;
      if (head > bottom && feet < top) {
        run.dead = true;
        run.deathKind = o.kind;
        run.deathH = o.h;
        run.chain = 0;
        run.lastBank = 0;
        return;
      }
    }
    var px = run.distance + PW * 0.5;
    var py = run.height + PH * 0.42;
    for (i = 0; i < run.coinList.length; i++) {
      o = run.coinList[i];
      if (o.taken) continue;
      var dx = px - o.x;
      var dy = py - o.y;
      if (dx * dx + dy * dy <= COIN_R * COIN_R) {
        o.taken = true;
        run.coins += 1;
        if (run.airborne || run.height > 0.0001) run.chain = (run.chain | 0) + 1;
      }
    }
  }

  function cull(run) {
    var keepO = [];
    var keepC = [];
    var i;
    for (i = 0; i < run.obstacles.length; i++) {
      if (run.obstacles[i].x + run.obstacles[i].w > run.distance - 80) keepO.push(run.obstacles[i]);
    }
    for (i = 0; i < run.coinList.length; i++) {
      if (!run.coinList[i].taken && run.coinList[i].x > run.distance - 40) keepC.push(run.coinList[i]);
      else if (run.coinList[i].taken && run.coinList[i].x > run.distance - 20) keepC.push(run.coinList[i]);
    }
    run.obstacles = keepO;
    run.coinList = keepC;
  }

  function integrate(run, dt, hold) {
    if (run.dead) return;
    if (run.height <= 0.0001 && run.vy <= 0) {
      run.height = 0;
      run.vy = 0;
      run.jumpsLeft = MAX_JUMPS;
      run.airborne = false;
    }
    var wasAir = !!run.airborne || run.height > 0.0001;
    if (run.buffer > 0) run.buffer -= dt;
    tryJump(run);
    var g = gravityAt(run.t);
    var rising = run.vy > 0 && run.height > 0;
    var floating = hold && rising && run.holdTime < HOLD_MAX;
    var gUse = floating ? g * HOLD_SCALE : g;
    if (floating) run.holdTime += dt;
    if (run.height > 0 || run.vy > 0) {
      run.vy -= gUse * dt;
      run.height += run.vy * dt;
      if (run.height > 250) {
        run.height = 250;
        if (run.vy > 0) run.vy = 0;
      }
      if (run.height <= 0) {
        run.height = 0;
        run.vy = 0;
        run.jumpsLeft = MAX_JUMPS;
        run.holdTime = 0;
      }
    }
    if (run.height > 0.0001) run.airborne = true;
    run.t += dt;
    run.distance = distanceAt(run.t);
    ensureWorld(run);
    collide(run);
    if (run.dead) run.chain = 0;
    else if (wasAir && run.height <= 0.0001) land(run);
    if (!run.checkpoint && run.t >= CHECKPOINT) run.checkpoint = true;
    if (((run.t * 8) | 0) % 24 === 0) cull(run);
    run.score = tally(run);
  }

  function step(run, dt, hold) {
    if (!run || run.dead) return run;
    if (dt > 0.05) dt = 0.05;
    if (dt < 0) dt = 0;
    if (hold && !run.holdPrev) run.buffer = BUFFER;
    run.holdPrev = !!hold;
    var left = dt;
    var guard = 0;
    while (left > 1e-8 && !run.dead && guard < 12) {
      var h = left > SLICE ? SLICE : left;
      integrate(run, h, !!hold);
      left -= h;
      guard += 1;
    }
    return run;
  }

  function layoutSig(seed, until) {
    var limit = until || 40;
    var run = createRun(seed);
    run.ghost = true;
    var rows = [];
    var safety = 0;
    while (run.t < limit && safety < 800) {
      step(run, 1 / 4, false);
      safety += 1;
    }
    var i;
    for (i = 0; i < run.obstacles.length; i++) {
      var o = run.obstacles[i];
      if (o.arrival <= limit) {
        rows.push(o.arrival.toFixed(3) + ':' + o.kind + ':' + o.w + 'x' + o.h + '@' + Math.round(o.x));
      }
    }
    return rows.join('|');
  }

  return {
    W: W,
    H: H,
    GROUND: GROUND,
    PLAYER_X: PLAYER_X,
    PW: PW,
    PH: PH,
    INSET_X: INSET_X,
    INSET_Y: INSET_Y,
    HURT_W: HURT_W,
    CHECKPOINT: CHECKPOINT,
    speedAt: speedAt,
    distanceAt: distanceAt,
    gravityAt: gravityAt,
    dailyStamp: dailyStamp,
    dailySeed: dailySeed,
    hashString: hashString,
    createRun: createRun,
    step: step,
    collide: collide,
    land: land,
    tally: tally,
    layoutSig: layoutSig
  };
});
