import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const src = readFileSync(join(root, 'escape/escape-3d.js'), 'utf8');
const game = readFileSync(join(root, 'escape/escape.js'), 'utf8');

// Gallery close-up looks toward +Z, so the first digit must sit on the screen-left wheel.
assert.match(src, /makeDial\(stair, 'stair', 0, 0\.64,/);
assert.match(src, /makeDial\(stair, 'stair', 1, 0\.46,/);
assert.match(src, /makeDial\(stair, 'stair', 2, 0\.28,/);
assert.match(src, /makeDial\(stair, 'stair', 3, 0\.1,/);
assert.match(src, /wheelSubmit\(hot\)/);
assert.match(game, /padOpenedAt < 300/);

console.log('escape wheel order and keypad guard ok');
