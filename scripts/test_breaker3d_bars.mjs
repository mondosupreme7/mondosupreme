import assert from 'node:assert/strict';
import { BAR_WARN_OUTLINE, breakerBarStyle } from '../arcade/breaker3d.js';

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

console.log('breaker 3d bars ok', outline);
