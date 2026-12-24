import assert from 'node:assert/strict';
import { projectBreakerPlayfield } from '../arcade/breaker3d.js';

const MARGIN = 4;
const VIEWS = [
  { name: '390x664', width: 298, height: 430 },
  { name: '320x568', width: 235, height: 340 },
  { name: 'logical', width: 360, height: 520 }
];

for (const view of VIEWS) {
  const projected = projectBreakerPlayfield(view.width, view.height);
  for (const [name, point] of Object.entries(projected)) {
    assert.ok(
      point.x >= MARGIN && point.x <= view.width - MARGIN,
      `${view.name} ${name} x=${point.x} outside [${MARGIN}, ${view.width - MARGIN}]`
    );
    assert.ok(
      point.y >= MARGIN && point.y <= view.height - MARGIN,
      `${view.name} ${name} y=${point.y} outside [${MARGIN}, ${view.height - MARGIN}]`
    );
  }
  console.log(
    view.name,
    'near',
    projected.nearLeft.x.toFixed(2),
    projected.nearRight.x.toFixed(2),
    'paddle',
    projected.paddleLeftOuter.x.toFixed(2),
    projected.paddleRightOuter.x.toFixed(2)
  );
}

console.log('breaker 3d framing ok');
