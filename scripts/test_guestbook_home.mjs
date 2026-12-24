import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
global.document = {
  readyState: 'loading',
  addEventListener() {},
  getElementById() { return null; },
  querySelector() { return null; }
};
const { cleanHome } = require('../guestbook.js');

const RULE = /^https:\/\/[^ \t\r\n]{1,180}$/;

assert.equal(cleanHome(''), '');
assert.equal(cleanHome('  https://example.com/path  '), 'https://example.com/path');
assert.equal(cleanHome('http://example.com'), null);
assert.equal(cleanHome('https://example.com/with space'), null);

const long = 'https://example.com/' + 'a'.repeat(200);
const sliced = cleanHome(long);
assert.equal(typeof sliced, 'string');
assert.ok(sliced.length <= 180);
assert.ok(RULE.test(sliced));

const maxOk = 'https://x.co/' + 'b'.repeat(180 - 'https://x.co/'.length);
assert.equal(cleanHome(maxOk), maxOk);
assert.ok(RULE.test(maxOk));

console.log('guestbook homepage cap matches the rules');
