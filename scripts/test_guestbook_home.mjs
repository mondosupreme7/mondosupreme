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

const RULE = /^https:\/\/[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+$/;

assert.equal(cleanHome(''), '');
assert.equal(cleanHome('  https://example.com/path  '), 'https://example.com/path');
assert.equal(cleanHome('https://example.com/dir88'), 'https://example.com/dir88');
assert.equal(cleanHome('https://example.net'), 'https://example.net');
assert.equal(cleanHome('http://example.com'), null);
assert.equal(cleanHome('https://example.com/with space'), null);

const long = 'https://example.com/' + 'a'.repeat(200);
assert.equal(cleanHome(long), null);

const tooLong = 'https://x.co/' + 'b'.repeat(181 - 'https://x.co/'.length);
assert.equal(tooLong.length, 181);
assert.equal(cleanHome(tooLong), null);

const maxOk = 'https://x.co/' + 'b'.repeat(180 - 'https://x.co/'.length);
assert.equal(maxOk.length, 180);
assert.equal(cleanHome(maxOk), maxOk);
assert.ok(RULE.test(maxOk));

console.log('guestbook homepage cap matches the rules');
