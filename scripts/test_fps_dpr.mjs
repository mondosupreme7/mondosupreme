import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const require = createRequire(import.meta.url);
let dprApi;
try {
  dprApi = require('../fps/fps-dpr.js');
} catch (err) {
  const sandbox = { module: { exports: {} }, exports: {} };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(readFileSync(new URL('../fps/fps-dpr.js', import.meta.url), 'utf8'), sandbox);
  dprApi = sandbox.module.exports.MONDO_FPS_DPR || sandbox.module.exports || sandbox.MONDO_FPS_DPR;
}

const {
  clampForcedDpr,
  createDprAdapter,
  createPerfSampler,
  nextDprStep,
  percentile,
  startDpr
} = dprApi;

assert.equal(typeof createDprAdapter, 'function');
assert.equal(startDpr(3, null), 2);
assert.equal(startDpr(1.25, null), 1.25);
assert.equal(startDpr(3, 2), 2);
assert.equal(clampForcedDpr('2'), 2);
assert.equal(clampForcedDpr('0.1'), 0.5);
assert.equal(clampForcedDpr('9'), 3);
assert.equal(clampForcedDpr('nope'), null);
assert.equal(nextDprStep(2, 3), 1.5);
assert.equal(nextDprStep(1.5, 3), 1);
assert.equal(nextDprStep(1, 3), 1);
assert.equal(nextDprStep(1.25, 1.25), 1);

function feed(adapter, interval, frames, startNow) {
  let now = startNow;
  let dpr = adapter.dpr();
  for (let i = 0; i < frames; i++) {
    now += interval;
    dpr = adapter.noteFrame(interval, now);
  }
  return { dpr, now };
}

const warmup = createDprAdapter({ deviceDpr: 3 });
let run = feed(warmup, 40, 30, 0);
assert.equal(run.now < 1500, true);
assert.equal(run.dpr, 2, 'slow frames in the first 1.5s do not step DPR down');
assert.equal(warmup.history.length, 1);

const hitch = createDprAdapter({ deviceDpr: 3 });
run = feed(hitch, 16, 100, 0);
assert.equal(run.dpr, 2);
for (let i = 0; i < 40; i++) {
  run.now += 120;
  hitch.noteFrame(120, run.now);
}
assert.equal(hitch.dpr(), 2, 'frames over 100ms are ignored');

const slow = createDprAdapter({ deviceDpr: 3 });
assert.equal(slow.dpr(), 2);
run = feed(slow, 40, 40, 0);
assert.equal(run.dpr, 2, 'warm-up plus sample fill does not step immediately');
run = feed(slow, 40, 80, run.now);
assert.equal(run.dpr, 1.5, 'sustained 40ms frames after warm-up step DPR down');
run = feed(slow, 40, 80, run.now);
assert.equal(run.dpr, 1, 'steps to 1 after another hold');
run = feed(slow, 16, 80, run.now);
assert.equal(run.dpr, 1, 'never steps back up mid-run');
assert.deepEqual(slow.history.map((row) => row.dpr), [2, 1.5, 1]);

const fast = createDprAdapter({ deviceDpr: 3 });
run = feed(fast, 16, 200, 0);
assert.equal(run.dpr, 2, 'stays at 2 when p95 is under 33ms');

const forced = createDprAdapter({ deviceDpr: 3, forced: 2 });
run = feed(forced, 40, 200, 0);
assert.equal(run.dpr, 2, 'forced dpr disables adaptation');
assert.equal(forced.history.length, 1);

const scratch = new Float32Array(8);
const series = new Float32Array([10, 20, 30, 40, 50]);
assert.equal(percentile(series, 5, scratch, 50), 30);
assert.equal(percentile(series, 5, scratch, 95), 50);
assert.equal(percentile(series, 0, scratch, 50), 0);

const perf = createPerfSampler();
let t = 0;
for (let i = 0; i < 20; i++) {
  t += 40;
  perf.noteFrame(40, t);
}
assert.equal(perf.stats().samples, 0, 'perf sampler skips the first 1.5s');
for (let i = 0; i < 40; i++) {
  t += 120;
  perf.noteFrame(120, t);
}
assert.equal(perf.stats().samples, 0, 'perf sampler ignores frames over 100ms');
for (let i = 0; i < 10; i++) {
  t += 20;
  perf.noteFrame(20, t);
}
const perfStats = perf.stats();
assert.equal(perfStats.samples, 10);
assert.equal(perfStats.p50, 20);
assert.equal(perfStats.p95, 20);

console.log('fps dpr step-down ok');
