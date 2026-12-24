import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { presenceFresh } = require('../chat/chat.js');

const now = 1_800_000_000_000;
assert.equal(presenceFresh(now - 1000, now), true);
assert.equal(presenceFresh(now - 179999, now), true);
assert.equal(presenceFresh(now - 180000, now), false);
assert.equal(presenceFresh(0, now), false);
assert.equal(presenceFresh(null, now), false);

console.log('chat presence read filter ignores entries older than 3 minutes');
