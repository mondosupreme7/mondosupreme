/* Beginner harness for Reedline.
   A run "sees" an obstacle when its left edge enters the screen, waits the
   reaction delay, then taps (or holds). Ten fixed seeds must put at least
   7 runs past the 30s lantern at each delay. */
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const R = require('../runner/reedline.js');

const SEEDS = [11, 29, 47, 83, 101, 256, 512, 1024, 2026, 9001];
const DT = 1 / 60;
const TAP = 0.06;

function screenLeft(run, obs) {
  return R.PLAYER_X + (obs.x - run.distance);
}

function botHold(run, bot, delay, holdFor) {
  if (run.t < bot.until) return true;
  var i, o, lead;
  for (i = 0; i < run.obstacles.length; i++) {
    o = run.obstacles[i];
    if (o.seenAt == null && screenLeft(run, o) <= R.W) o.seenAt = run.t;
    if (o.seenAt == null || o.acted) continue;
    if (run.t + 1e-6 < o.seenAt + delay) continue;
    lead = o.x - run.distance - R.HURT_W;
    o.acted = true;
    if (lead > -o.w - 4) {
      bot.until = run.t + holdFor;
      return true;
    }
  }
  return false;
}

function runSeed(seed, delay, holdFor, limit) {
  var run = R.createRun(seed);
  var bot = { until: -1 };
  var minClear = 999;
  var cap = limit || 32;
  var frames = 0;
  while (run.t < cap && !run.dead && frames < 8000) {
    var hold = botHold(run, bot, delay, holdFor);
    R.step(run, DT, hold);
    var left = run.distance + R.INSET_X;
    var right = run.distance + R.HURT_W;
    var j, o, need, clear;
    for (j = 0; j < run.obstacles.length; j++) {
      o = run.obstacles[j];
      if (right <= o.x || left >= o.x + o.w) continue;
      need = (o.lift || 0) + o.h - R.INSET_Y;
      clear = run.height - need;
      if (clear < minClear) minClear = clear;
    }
    frames += 1;
  }
  return {
    seed: seed,
    t: run.t,
    dead: run.dead,
    kind: run.deathKind || '',
    h: run.deathH || 0,
    height: run.height,
    score: run.score,
    coins: run.coins,
    checkpoint: !!run.checkpoint || (run.t >= R.CHECKPOINT && !run.dead),
    minClear: minClear
  };
}

function suite(delay, holdFor, seeds) {
  var rows = seeds.map(function (seed) {
    return runSeed(seed, delay, holdFor, 32);
  });
  var passed = rows.filter(function (row) { return row.checkpoint && !row.dead; }).length;
  return { delay: delay, holdFor: holdFor, passed: passed, total: rows.length, rows: rows };
}

function line(result) {
  var ms = Math.round(result.delay * 1000);
  var hold = Math.round(result.holdFor * 1000);
  var bits = result.rows.map(function (row) {
    if (row.checkpoint && !row.dead) return row.seed + ':ok';
    return row.seed + ':died ' + row.t.toFixed(2) + 's ' + row.kind + ' h' + row.h + ' feet ' + row.height.toFixed(1);
  });
  var clears = result.rows.filter(function (row) { return row.checkpoint && !row.dead; }).map(function (row) { return row.minClear; });
  var margin = clears.length ? Math.min.apply(null, clears) : 0;
  return {
    label: ms + 'ms reaction, ' + hold + 'ms hold',
    passed: result.passed + '/' + result.total,
    margin: margin,
    detail: bits.join('\n    ')
  };
}

var tapFast = suite(0.35, TAP, SEEDS);
var tapSlow = suite(1.2, TAP, SEEDS);
var holdFast = suite(0.35, 0.18, SEEDS);
var holdSlow = suite(1.2, 0.18, SEEDS);

var reports = [tapFast, tapSlow, holdFast, holdSlow].map(line);
reports.forEach(function (report) {
  console.log(report.label + ': ' + report.passed + '  min clearance ' + report.margin.toFixed(1));
  console.log('    ' + report.detail);
});

var noJump = R.createRun(SEEDS[0]);
var n = 0;
while (noJump.t < 20 && !noJump.dead && n < 2000) {
  R.step(noJump, DT, false);
  n += 1;
}
console.log('no-jump seed ' + SEEDS[0] + ': ' + (noJump.dead ? 'died ' + noJump.t.toFixed(2) + 's' : 'survived'));

var stamp = '2026-12-01';
var daily = R.dailySeed(new Date(Date.UTC(2026, 11, 1)));
var dailyRun = runSeed(daily, 1.2, TAP, 32);
console.log('daily ' + stamp + ' seed ' + daily + ' at 1200ms: ' + (dailyRun.checkpoint && !dailyRun.dead ? 'reached 30s' : 'died ' + dailyRun.t.toFixed(2) + 's ' + dailyRun.kind));

var sigA = R.layoutSig(daily, 36);
var sigB = R.layoutSig(daily, 36);
var sigC = R.layoutSig(daily ^ 0x1111, 36);
console.log('daily layout stable: ' + (sigA === sigB && sigA !== sigC && sigA.length > 20));

var gate = tapFast.passed >= 7 && tapSlow.passed >= 7 && noJump.dead && sigA === sigB && sigA !== sigC && dailyRun.checkpoint && !dailyRun.dead;

console.log(gate ? 'HARNESS PASS' : 'HARNESS FAIL');
process.exit(gate ? 0 : 1);
