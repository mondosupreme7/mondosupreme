/**
 * Guestbook Realtime Database rules tests.
 *
 *   cd ops/guestbook-rules && npm install && npm test
 *
 * Uses the Firebase Database emulator and a demo project. No secrets.
 */
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  assertFails,
  assertSucceeds,
  initializeTestEnvironment
} from '@firebase/rules-unit-testing';
import { ref, serverTimestamp, update } from 'firebase/database';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const RULES = readFileSync(resolve(ROOT, 'board/database.rules.json'), 'utf8');

function homepage180() {
  const prefix = 'https://example.com/';
  return prefix + 'a'.repeat(180 - prefix.length);
}

function homepage181() {
  const prefix = 'https://example.com/';
  return prefix + 'a'.repeat(181 - prefix.length);
}

function entryPayload(uid, homepage) {
  return {
    name: 'Guest',
    note: 'hello book',
    author: uid,
    stamp: 'sun',
    homepage,
    location: '',
    createdAt: serverTimestamp()
  };
}

async function postEntry(db, uid, homepage) {
  const id = uid + '_' + Date.now();
  return update(ref(db), {
    ['guestbook/rate/' + uid]: serverTimestamp(),
    ['guestbook/entries/' + id]: entryPayload(uid, homepage)
  });
}

const env = await initializeTestEnvironment({
  projectId: 'demo-mondo-guestbook-rules',
  database: {
    host: '127.0.0.1',
    port: 9000,
    rules: RULES
  }
});

let failed = 0;
async function check(name, fn) {
  try {
    await fn();
    console.log('PASS', name);
  } catch (err) {
    failed += 1;
    console.error('FAIL', name);
    console.error(err);
  }
}

try {
  await env.clearDatabase();

  await check('homepage https://example.com/dir88 is allowed', async () => {
    const uid = 'guest-dir88';
    const db = env.authenticatedContext(uid).database();
    await assertSucceeds(postEntry(db, uid, 'https://example.com/dir88'));
  });

  await check('homepage https://example.net is allowed', async () => {
    const uid = 'guest-net';
    const db = env.authenticatedContext(uid).database();
    await assertSucceeds(postEntry(db, uid, 'https://example.net'));
  });

  await check('homepage with a space is denied', async () => {
    const uid = 'guest-space';
    const db = env.authenticatedContext(uid).database();
    await assertFails(postEntry(db, uid, 'https://example.com/with space'));
  });

  await check('181-char full homepage URL is denied', async () => {
    const uid = 'guest-181';
    const url = homepage181();
    if (url.length !== 181) throw new Error('expected 181-char URL, got ' + url.length);
    const db = env.authenticatedContext(uid).database();
    await assertFails(postEntry(db, uid, url));
  });

  await check('180-char full homepage URL is allowed', async () => {
    const uid = 'guest-180';
    const url = homepage180();
    if (url.length !== 180) throw new Error('expected 180-char URL, got ' + url.length);
    const db = env.authenticatedContext(uid).database();
    await assertSucceeds(postEntry(db, uid, url));
  });
} finally {
  await env.cleanup();
}

if (failed) {
  console.error(failed + ' guestbook rules tests failed');
  process.exit(1);
}
console.log('All guestbook rules tests passed');
