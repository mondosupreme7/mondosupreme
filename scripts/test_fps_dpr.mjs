import assert from 'node:assert/strict';
import {
  clampForcedDpr,
  createDprAdapter,
  nextDprStep,
  startDpr
} from '../fps/fps-dpr.js';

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

const slow = createDprAdapter({ deviceDpr: 3 });
assert.equal(slow.dpr(), 2);
let run = feed(slow, 40, 50, 0);
assert.equal(run.dpr, 2, 'does not step before the 2s hold');
run = feed(slow, 40, 30, run.now);
assert.equal(run.dpr, 1.5, 'steps to 1.5 after p95 stays high');
run = feed(slow, 40, 80, run.now);
assert.equal(run.dpr, 1, 'steps to 1 after another hold');
run = feed(slow, 16, 80, run.now);
assert.equal(run.dpr, 1, 'never steps back up mid-run');
assert.deepEqual(slow.history.map((row) => row.dpr), [2, 1.5, 1]);

const fast = createDprAdapter({ deviceDpr: 3 });
run = feed(fast, 16, 120, 0);
assert.equal(run.dpr, 2, 'stays at 2 when p95 is under 33ms');

const forced = createDprAdapter({ deviceDpr: 3, forced: 2 });
run = feed(forced, 40, 120, 0);
assert.equal(run.dpr, 2, 'forced dpr disables adaptation');
assert.equal(forced.history.length, 1);

console.log('fps dpr step-down ok');
