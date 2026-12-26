import assert from 'node:assert/strict';
import { BAR_PULSE_HZ, BAR_WARN_OUTLINE, PADDLE_GLOW, breakerBarStyle, breakerPaddleGlow, breakerWarnWave } from '../arcade/breaker3d.js';

function mixHex(a, b, t) {
  const pa = parseInt(a.slice(1), 16);
  const pb = parseInt(b.slice(1), 16);
  const ch = s => Math.round(((pa >> s) & 255) + ((((pb >> s) & 255) - ((pa >> s) & 255)) * t));
  return '#' + [16, 8, 0].map(s => ch(s).toString(16).padStart(2, '0')).join('');
}

const outline = mixHex('#e0f2fe', '#ffffff', 0.35);
assert.equal(BAR_WARN_OUTLINE, outline);

const fresh = breakerBarStyle(8, false, 0, '#4ade80');
assert.equal(fresh.tall, 1);
assert.equal(fresh.fill, '#4ade80');
assert.equal(fresh.track, '#020617');

const reducedA = breakerBarStyle(1.5, false, 0, '#4ade80');
const reducedB = breakerBarStyle(1.5, false, 480, '#f0abfc');
assert.equal(reducedA.tall, 1);
assert.equal(reducedA.fill, '#4ade80');
assert.equal(reducedA.track, outline);
assert.equal(reducedB.tall, 1);
assert.equal(reducedB.fill, '#f0abfc');
assert.equal(reducedB.track, outline);
assert.notEqual(reducedA.track, fresh.track);

const pulsedA = breakerBarStyle(1.5, true, 0, '#4ade80');
const pulsedB = breakerBarStyle(1.5, true, 180, '#4ade80');
assert.ok(pulsedA.tall > 1);
assert.notEqual(pulsedA.fill, '#4ade80');
assert.equal(pulsedA.track, '#020617');
assert.notEqual(pulsedA.tall, pulsedB.tall);

assert.ok(BAR_PULSE_HZ > 0 && BAR_PULSE_HZ <= 3);
assert.equal(breakerWarnWave(1.5, false, 0), 0);
assert.equal(breakerWarnWave(4, true, 0), 0);
assert.equal(breakerPaddleGlow(8, 0, true, 120), PADDLE_GLOW);
assert.equal(breakerPaddleGlow(1.2, 0, false, 120), PADDLE_GLOW);
assert.ok(breakerPaddleGlow(1.2, 0, true, 0) !== breakerPaddleGlow(1.2, 0, true, 180));

let peaks = 0;
let prev = breakerWarnWave(1.5, true, 0);
let rising = false;
for (let t = 16; t <= 1000; t += 16) {
  const wave = breakerWarnWave(1.5, true, t);
  if (wave > prev) rising = true;
  else if (rising && wave < prev) {
    peaks += 1;
    rising = false;
  }
  prev = wave;
}
assert.ok(peaks <= 3, `pulse peaks ${peaks} exceed 3 per second`);

console.log('breaker 3d bars ok', outline, 'peaks', peaks);
