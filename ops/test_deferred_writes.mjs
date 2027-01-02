#!/usr/bin/env node
/* Delayed-auth write test for the deferred Firebase loader.
   Checks that writes made before Firebase/auth are ready are queued and land
   exactly once after auth arrives:
     1. arcade score post      -> arcade/scores/<cart>/<uid>_...
     2. connections/sudoku     -> puzzles/sudoku/<size>/<date>/<uid>
     3. launches sighting      -> launches/sightings/<key>
     4. chat message           -> chat/m/<uid>_<day>_<seq>
     5. guestbook entry        -> guestbook/entries/<uid>_...
   Chat and guestbook posts are made after Firebase is ready but before the
   anonymous user arrives. The 'retry' case also checks their on-device fallback.
   The Firebase SDK is replaced by an in-page mock, so nothing reaches the live
   database. Any real firebaseio write (REST or WebSocket) is aborted and counted.
   Auth cases: anonymous sign-in delayed 3 s, delayed 10 s, and a loader failure
   (appcheck.js blocked once) followed by Retry.

   Run (Playwright with WebKit and Firefox installed):
     BASE=http://127.0.0.1:8000 node ops/test_deferred_writes.mjs
     BASE=https://<preview>.workers.dev node ops/test_deferred_writes.mjs
   Optional: PLAYWRIGHT_MODULE=/path/to/playwright (default: "playwright"),
             BROWSERS=webkit,firefox, CASES=3s,10s,retry
             GAMES=arcade,connections,launches,chat,guestbook
*/
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const pw = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const { devices } = pw;
const BASE = (process.env.BASE || 'http://127.0.0.1:8000').replace(/\/$/, '');
const BROWSERS = (process.env.BROWSERS || 'webkit,firefox').split(',');
const CASES = (process.env.CASES || '3s,10s,retry').split(',');
const GAMES = (process.env.GAMES || 'arcade,connections,launches,chat,guestbook').split(',');
const sleep = ms => new Promise(r => setTimeout(r, ms));

const MOCK = `
(function(){
  var delay = window.__authDelay || 0;
  var listeners = [];
  var auth = { currentUser: null };
  var guest = { uid: 'qa-guest', email: null, isAnonymous: true, getIdToken: function(){ return Promise.resolve('qa'); } };
  function emit(u){ auth.currentUser = u; listeners.slice().forEach(function(f){ f(u); }); }
  Object.assign(auth, {
    onAuthStateChanged: function(fn){ var live = true; var f = function(u){ if (live) fn(u); }; listeners.push(f); setTimeout(function(){ if (live) fn(auth.currentUser); }, 20); return function(){ live = false; }; },
    signInAnonymously: function(){ window.__signInCalls = (window.__signInCalls || 0) + 1; return new Promise(function(res){ setTimeout(function(){ if (!auth.currentUser) { window.__authAt = Math.round(performance.now()); emit(guest); } res({ user: auth.currentUser }); }, delay); }); },
    signInWithEmailAndPassword: function(){ return Promise.reject(new Error('mock')); },
    signOut: function(){ emit(null); return Promise.resolve(); },
    setPersistence: function(){ return Promise.resolve(); }
  });
  window.__releaseAuth = function(){ if (!auth.currentUser) window.__authAt = Math.round(performance.now()); emit(guest); emit(guest); };
  var authFn = function(){ return auth; }; authFn.Auth = { Persistence: { LOCAL: 'local', SESSION: 'session', NONE: 'none' } };
  function snap(path){ return { val: function(){ return path === '.info/connected' ? true : null; }, exists: function(){ return false; }, key: path.split('/').pop(), forEach: function(){}, child: function(k){ return snap(path + '/' + k); } }; }
  var pushN = 0;
  function ref(path){
    path = path || '';
    var o = { key: path.split('/').pop(), path: path,
      child: function(k){ return ref(path + '/' + k); }, on: function(ev, cb){ setTimeout(function(){ cb(snap(path)); }, 30); return cb; }, off: function(){},
      once: function(){ return Promise.resolve(snap(path)); }, get: function(){ return Promise.resolve(snap(path)); },
      set: function(val){ (window.__writes = window.__writes || []).push({ op: 'set', path: path, val: val, t: Math.round(performance.now()), authed: !!auth.currentUser }); return Promise.resolve(); },
      update: function(val){ (window.__writes = window.__writes || []).push({ op: 'update', path: path, val: val, t: Math.round(performance.now()), authed: !!auth.currentUser }); return Promise.resolve(); },
      remove: function(){ return Promise.resolve(); },
      push: function(val){ pushN++; var child = ref(path + '/mockpush' + pushN); if (val !== undefined) child.set(val); return child; },
      transaction: function(){ return Promise.resolve({ committed: true, snapshot: snap(path) }); },
      orderByChild: function(){ return o; }, orderByKey: function(){ return o; }, limitToLast: function(){ return o; }, limitToFirst: function(){ return o; }, startAt: function(){ return o; }, endAt: function(){ return o; }, equalTo: function(){ return o; },
      onDisconnect: function(){ return ref(path); } };
    return o;
  }
  var db = { ref: ref };
  window.firebase = { apps: [], initializeApp: function(){ var a = { name: '[DEFAULT]' }; this.apps.push(a); return a; }, auth: authFn,
    database: Object.assign(function(){ return db; }, { ServerValue: { TIMESTAMP: { '.sv': 'timestamp' } } }),
    appCheck: Object.assign(function(){ return { activate: function(){}, getToken: function(){ return Promise.resolve({ token: 'qa' }); } }; }, { ReCaptchaEnterpriseProvider: function(){} }) };
})();`;

async function newPage(browser, delay, blockAppcheckOnce) {
  const ctx = await browser.newContext({ ...devices['iPhone 13'], defaultBrowserType: undefined, viewport: { width: 390, height: 664 }, colorScheme: 'dark', serviceWorkers: 'block' });
  await ctx.addInitScript(d => { window.__authDelay = d; }, delay);
  await ctx.route(/\/board\/vendor\/firebase\/[^/]+/, r => r.fulfill({ contentType: 'application/javascript', body: r.request().url().includes('firebase-app-compat') ? MOCK : '' }));
  const gate = { on: !!blockAppcheckOnce, blocked: 0 };
  if (blockAppcheckOnce) {
    await ctx.route(/\/appcheck\.js/, r => { if (gate.on) { gate.blocked++; return r.abort(); } return r.continue(); });
  }
  const live = [];
  await ctx.route(/firebaseio\.com/, r => { if (r.request().method() !== 'GET') live.push(r.request().method() + ' ' + r.request().url().split('?')[0]); return r.abort(); });
  await ctx.route(/identitytoolkit|securetoken|firebaseappcheck|recaptcha/, r => r.abort());
  await ctx.routeWebSocket(/firebaseio\.com/, ws => { live.push('ws'); ws.close(); });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message.slice(0, 160)));
  return { ctx, page, live, errors, gate };
}

const writes = page => page.evaluate(() => window.__writes || []);
const state = page => page.evaluate(() => ({ ready: !!window.__mondoFirebaseReady, failed: !!window.__mondoFirebaseFailed, authAt: window.__authAt || null, note: !!document.getElementById('authLoadError'), retry: !!document.getElementById('authLoadRetry') }));

async function seedSudoku(page) {
  await page.goto(BASE + '/connections/#sudoku');
  await sleep(1200);
  await page.evaluate(() => {
    const d = JSON.parse(localStorage.getItem('mondosupreme.puzzles.v1') || '{}');
    for (const k of Object.keys(d.sudoku || {})) { const s = d.sudoku[k]; s.values = s.solved.map(r => r.slice()); s.ended = 0; }
    localStorage.setItem('mondosupreme.puzzles.v1', JSON.stringify(d));
  });
}

async function arcadePost(page) {
  await page.goto(BASE + '/arcade/?cart=breaker');
  await sleep(800);
  await page.locator('#btnStart').click();
  await sleep(300);
  await page.keyboard.press('Space');
  await page.locator('#btnFire').click({ force: true }).catch(() => {});
  await sleep(1800);
  await page.locator('#btnQuit').click();
  await sleep(400);
  await page.fill('#initials', 'QADEL');
  await page.locator('#btnPost').click();
}

function arcadeWrites(ws) {
  const out = [];
  for (const w of ws) if (w.op === 'update' && w.val) for (const k of Object.keys(w.val)) if (k.startsWith('arcade/scores/')) out.push({ path: k, val: w.val[k], t: w.t, authed: w.authed });
  return out;
}

async function runCase(browser, bn, caseName) {
  const delay = caseName === '10s' ? 10000 : 3000;
  const retry = caseName === 'retry';
  const results = [];
  for (const game of ['arcade', 'connections', 'launches'].filter(g => GAMES.includes(g))) {
    const { ctx, page, live, errors, gate } = await newPage(browser, delay, retry);
    gate.on = false;
    const res = { browser: bn, case: caseName, game, ok: false };
    try {
      if (game === 'connections') await seedSudoku(page);
      gate.on = retry;
      if (game === 'arcade') {
        await arcadePost(page);
      } else if (game === 'connections') {
        await page.goto(BASE + '/connections/?run=2#sudoku');
        await sleep(800);
        await page.mouse.click(5, 400);
      } else {
        await page.goto(BASE + '/launches/');
        await sleep(800);
        await page.fill('#seeName', 'QALaunch');
        await page.selectOption('#seePad', '40');
        await page.selectOption('#seeLook', 'east');
        await page.fill('#seeNote', 'QA delayed sighting test');
        await page.locator('#sightForm button[type=submit]').click();
      }
      await sleep(600);
      res.beforeAuth = (await writes(page)).length;
      res.stateAfterSubmit = await state(page);
      if (retry) {
        for (let i = 0; i < 20 && !(await state(page)).retry; i++) await sleep(250);
        res.noteShown = (await state(page)).note;
        res.writesWhileFailed = (await writes(page)).length;
        gate.on = false; // appcheck.js loads again from here
        await page.locator('#authLoadRetry').click();
      }
      await sleep(delay + 6000);
      const ws = await writes(page);
      res.state = await state(page);
      let hits = [];
      if (game === 'arcade') hits = arcadeWrites(ws);
      if (game === 'connections') hits = ws.filter(w => w.op === 'set' && /^puzzles\/sudoku\/6\/\d{4}-\d{2}-\d{2}\/qa-guest$/.test(w.path));
      if (game === 'launches') hits = ws.filter(w => w.op === 'set' && /^launches\/sightings\/[^/]+$/.test(w.path));
      res.count = hits.length;
      res.hits = hits.map(h => ({ path: h.path, val: h.val, t: h.t, authed: h.authed }));
      const v = hits[0] && hits[0].val;
      let payloadOk = false;
      if (v && game === 'arcade') payloadOk = v.name === 'QADEL' && typeof v.score === 'number' && v.author === 'qa-guest' && typeof v.seq === 'number';
      if (v && game === 'connections') payloadOk = typeof v.ms === 'number' && typeof v.streak === 'number' && v.name === 'Guest';
      if (v && game === 'launches') payloadOk = v.name === 'QALaunch' && v.pad === '40' && v.look === 'east' && v.note === 'QA delayed sighting test' && v.author === 'qa-guest';
      res.payloadOk = payloadOk;
      res.afterAuth = hits.every(h => h.authed);
      res.live = live;
      res.pageErrors = errors;
      res.ok = hits.length === 1 && payloadOk && res.afterAuth && live.length === 0 && (!retry || (res.noteShown && res.writesWhileFailed === 0));
    } catch (e) {
      res.failure = String(e.message).slice(0, 200);
    }
    results.push(res);
    await ctx.close();
  }
  return results;
}

function communityWrites(ws, game) {
  const prefix = game === 'chat' ? 'chat/m/' : 'guestbook/entries/';
  const out = [];
  for (const w of ws) {
    if (w.op === 'update' && w.path === '' && w.val) {
      for (const k of Object.keys(w.val)) if (k.startsWith(prefix)) out.push({ path: k, val: w.val[k], updates: w.val, t: w.t, authed: w.authed });
    } else if (w.path.startsWith(prefix)) out.push({ path: w.path, val: w.val, updates: {}, t: w.t, authed: w.authed });
  }
  return out;
}

async function runCommunity(browser, bn, caseName, game) {
  const fallback = caseName === 'retry';
  const delay = caseName === '10s' ? 10000 : 3000;
  // Hold anonymous auth until this test releases it after the post.
  const { ctx, page, live, errors, gate } = await newPage(browser, 120000, fallback);
  const consoleErrors = [];
  page.on('console', m => { if (m.type() === 'error') consoleErrors.push(m.text().slice(0, 300)); });
  const res = { browser: bn, case: caseName, game, ok: false };
  try {
    await page.goto(BASE + '/' + game + '/');
    await page.waitForFunction(() => typeof window.mondoLoadFirebase === 'function');
    const text = 'QA ready-gap ' + game + ' ' + caseName;
    const submit = async () => {
      if (game === 'chat') {
        await page.fill('#text', text);
        await page.locator('#send').click();
      } else {
        await page.fill('#gbName', 'QAGuest');
        await page.fill('#gbNote', text);
        await page.locator('#gbSign').click();
      }
    };
    if (fallback) {
      await page.evaluate(() => window.mondoLoadFirebase().catch(() => {}));
      await submit();
      await sleep(800);
      const local = await page.evaluate(({ game, text }) => {
        if (game === 'chat') return document.getElementById('log').textContent.split(text).length - 1;
        return JSON.parse(localStorage.getItem('mondosupreme.guestbook.v1') || '[]').filter(r => r.note === text).length;
      }, { game, text });
      const failedWrites = communityWrites(await writes(page), game);
      gate.on = false;
      await page.locator('#authLoadRetry').click();
      await page.waitForFunction(() => window.__mondoFirebaseReady && window.firebase && window.__releaseAuth);
      await sleep(300);
      await page.evaluate(() => window.__releaseAuth());
      await sleep(500);
      res.local = local;
      res.count = communityWrites(await writes(page), game).length;
      res.ok = gate.blocked > 0 && local === 1 && failedWrites.length === 0 && res.count === 0 && errors.length === 0;
    } else {
      // Fill the form first so the submitted post happens entirely in the auth gap.
      if (game === 'chat') await page.fill('#text', text);
      else {
        await page.fill('#gbName', 'QAGuest');
        await page.fill('#gbNote', text);
      }
      await page.evaluate(() => window.mondoLoadFirebase());
      await page.waitForFunction(game => window.__mondoFirebaseReady && window.firebase && firebase.apps.length &&
        (game !== 'chat' || window.__mondoChatOwnsAuth), game);
      await sleep(300);
      const day = Math.floor(Date.now() / 86400000) * 86400000;
      res.atSubmit = await page.evaluate(() => ({
        ready: !!window.__mondoFirebaseReady,
        user: !!(window.firebase && firebase.auth && firebase.auth().currentUser),
        t: Math.round(performance.now())
      }));
      const started = Date.now();
      await page.locator(game === 'chat' ? '#send' : '#gbSign').click();
      if (game === 'guestbook') {
        // A repeated guestbook submit while the first is pending must be ignored.
        await page.evaluate(() => document.getElementById('gbForm').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true })));
      }
      await sleep(Math.max(0, delay - (Date.now() - started)));
      res.beforeAuth = communityWrites(await writes(page), game).length;
      res.waitedMs = Date.now() - started;
      res.stillWaiting = await page.evaluate(() => !!window.__mondoFirebaseReady && !firebase.auth().currentUser);
      await page.evaluate(() => window.__releaseAuth());
      await sleep(1500);
      // Repeated auth notifications and a repeated loader call must not resend.
      await page.evaluate(async () => {
        window.__releaseAuth();
        await window.mondoLoadFirebase();
        document.dispatchEvent(new Event('mondo-firebase'));
      });
      await sleep(1000);
      const hits = communityWrites(await writes(page), game);
      res.count = hits.length;
      res.hits = hits.map(h => ({ path: h.path, val: h.val, t: h.t, authed: h.authed }));
      const h = hits[0];
      const ts = { '.sv': 'timestamp' };
      let expected, pathOk = false, extraOk = false;
      if (game === 'chat') {
        expected = { author: 'qa-guest', name: 'Guest', text, seq: 1, day, t: ts };
        pathOk = !!h && [day, day + 86400000].some(d => h.path === 'chat/m/qa-guest_' + d + '_1');
        if (h && h.path !== 'chat/m/qa-guest_' + day + '_1') expected.day = day + 86400000;
        extraOk = !!h && JSON.stringify(h.updates['chat/c/qa-guest']) === JSON.stringify({ n: 1, day: expected.day }) &&
          JSON.stringify(h.updates['chat/rate/qa-guest']) === JSON.stringify(ts);
      } else {
        expected = { name: 'QAGuest', stamp: 'sun', note: text, homepage: '', location: '', createdAt: ts, author: 'qa-guest' };
        pathOk = !!h && /^guestbook\/entries\/qa-guest_[0-9a-z]+$/.test(h.path);
        extraOk = !!h && JSON.stringify(h.updates['guestbook/rate/qa-guest']) === JSON.stringify(ts);
      }
      const same = (a, b) => !!a && Object.keys(a).length === Object.keys(b).length &&
        Object.keys(b).every(k => JSON.stringify(a[k]) === JSON.stringify(b[k]));
      res.payloadOk = !!h && pathOk && extraOk && same(h.val, expected) && Object.keys(h.updates).length === (game === 'chat' ? 3 : 2);
      res.authWaited = await page.evaluate(() => window.__authAt || 0);
      res.ok = res.atSubmit.ready && !res.atSubmit.user && res.stillWaiting && res.waitedMs >= delay &&
        res.beforeAuth === 0 && hits.length === 1 && res.payloadOk && h.authed &&
        h.t - res.atSubmit.t >= delay && errors.length === 0;
    }
    res.live = live;
    res.pageErrors = errors;
    res.consoleErrors = consoleErrors;
    res.ok = res.ok && live.length === 0;
  } catch (e) {
    res.failure = String(e.message).slice(0, 300);
  }
  await ctx.close();
  return res;
}

let failures = 0;
for (const bn of BROWSERS) {
  const browser = await pw[bn].launch();
  for (const c of CASES) {
    for (const r of await runCase(browser, bn, c)) {
      if (!r.ok) failures++;
      console.log(JSON.stringify(r));
    }
    const community = await Promise.all(['chat', 'guestbook'].filter(g => GAMES.includes(g)).map(g => runCommunity(browser, bn, c, g)));
    for (const r of community) {
      if (!r.ok) failures++;
      console.log(JSON.stringify(r));
    }
  }
  await browser.close();
}
console.log(failures ? 'FAIL ' + failures : 'PASS');
process.exit(failures ? 1 : 0);
