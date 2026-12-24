/**
 * Chat Realtime Database rules tests.
 *
 *   cd ops/chat-rules && npm install && npm test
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
import { ref, serverTimestamp, set, update } from 'firebase/database';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const RULES = readFileSync(resolve(ROOT, 'board/database.rules.json'), 'utf8');
const RATE_MS = 400;

const ALICE = 'alice-uid';
const BOB = 'bob-uid';
const ADMIN = 'admin-uid';

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

function messagePayload(uid, text) {
  const day = Math.floor(Date.now() / 86400000) * 86400000;
  return {
    author: uid,
    name: 'Guest',
    text,
    seq: 1,
    day,
    t: serverTimestamp()
  };
}

async function postMessage(db, uid, text) {
  const day = Math.floor(Date.now() / 86400000) * 86400000;
  const id = uid + '_' + day + '_1_' + Date.now();
  return update(ref(db), {
    ['chat/c/' + uid]: { n: 1, day },
    ['chat/rate/' + uid]: serverTimestamp(),
    ['chat/m/' + id]: messagePayload(uid, text)
  });
}

const env = await initializeTestEnvironment({
  projectId: 'demo-mondo-chat-rules',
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
  await env.withSecurityRulesDisabled(async context => {
    await set(ref(context.database(), 'admins/' + ADMIN), true);
  });

  await check('presence write for own uid is allowed', async () => {
    const db = env.authenticatedContext(ALICE).database();
    await assertSucceeds(set(ref(db, 'chat/presence/' + ALICE), { t: Date.now(), name: 'Guest' }));
  });

  await check('presence write for another uid is denied', async () => {
    const db = env.authenticatedContext(ALICE).database();
    await assertFails(set(ref(db, 'chat/presence/' + BOB), { t: Date.now(), name: 'Guest' }));
  });

  await check('unauthenticated presence write is denied', async () => {
    const db = env.unauthenticatedContext().database();
    await assertFails(set(ref(db, 'chat/presence/' + ALICE), { t: Date.now(), name: 'Guest' }));
  });

  await check('first chat message with atomic rate update is allowed', async () => {
    const db = env.authenticatedContext(ALICE).database();
    await assertSucceeds(postMessage(db, ALICE, 'hello room'));
  });

  await check('second chat write within 400 ms is denied', async () => {
    const db = env.authenticatedContext(ALICE).database();
    await assertFails(postMessage(db, ALICE, 'too fast'));
  });

  await check('chat write after 400 ms is allowed', async () => {
    await sleep(RATE_MS + 50);
    const db = env.authenticatedContext(ALICE).database();
    await assertSucceeds(postMessage(db, ALICE, 'after cooldown'));
  });

  await check('banned uid message write is denied', async () => {
    const adminDb = env.authenticatedContext(ADMIN).database();
    await assertSucceeds(set(ref(adminDb, 'chat/bans/' + BOB), true));
    const db = env.authenticatedContext(BOB).database();
    await assertFails(postMessage(db, BOB, 'banned post'));
  });

  await check('banned uid presence write is denied', async () => {
    const db = env.authenticatedContext(BOB).database();
    await assertFails(set(ref(db, 'chat/presence/' + BOB), { t: Date.now(), name: 'Guest' }));
  });

  await check('banned uid can still clear own presence', async () => {
    await env.withSecurityRulesDisabled(async context => {
      await set(ref(context.database(), 'chat/presence/' + BOB), { t: Date.now(), name: 'Guest' });
    });
    const db = env.authenticatedContext(BOB).database();
    await assertSucceeds(set(ref(db, 'chat/presence/' + BOB), null));
  });

  await check('non-admin cannot write a ban', async () => {
    const db = env.authenticatedContext(ALICE).database();
    await assertFails(set(ref(db, 'chat/bans/' + BOB), true));
  });

  const EDIT_ID = 'alice-edit-msg';
  const BAN_ID = 'bob-ban-msg';
  await env.withSecurityRulesDisabled(async context => {
    const day = Math.floor(Date.now() / 86400000) * 86400000;
    await set(ref(context.database(), 'chat/m/' + EDIT_ID), {
      author: ALICE, name: 'Guest', text: 'original', seq: 1, day, t: Date.now()
    });
    await set(ref(context.database(), 'chat/m/' + BAN_ID), {
      author: BOB, name: 'Guest', text: 'banned original', seq: 1, day, t: Date.now()
    });
  });

  await check('edit without a rate update is denied', async () => {
    const db = env.authenticatedContext(ALICE).database();
    await assertFails(set(ref(db, 'chat/m/' + EDIT_ID), {
      author: ALICE, name: 'Guest', text: 'edited', seq: 1,
      day: Math.floor(Date.now() / 86400000) * 86400000, t: Date.now()
    }));
  });

  await check('banned author edit is denied', async () => {
    const db = env.authenticatedContext(BOB).database();
    await assertFails(set(ref(db, 'chat/m/' + BAN_ID), {
      author: BOB, name: 'Guest', text: 'banned edit', seq: 1,
      day: Math.floor(Date.now() / 86400000) * 86400000, t: Date.now()
    }));
  });

  await check('another user delete is denied', async () => {
    const db = env.authenticatedContext(ALICE).database();
    await assertFails(set(ref(db, 'chat/m/' + BAN_ID), null));
  });

  await check('banned author delete is allowed', async () => {
    const db = env.authenticatedContext(BOB).database();
    await assertSucceeds(set(ref(db, 'chat/m/' + BAN_ID), null));
  });
} finally {
  await env.cleanup();
}

if (failed) {
  console.error(failed + ' chat rules tests failed');
  process.exit(1);
}
console.log('All chat rules tests passed');
