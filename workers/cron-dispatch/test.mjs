// node workers/cron-dispatch/test.mjs
// ci-gate runs this file. It checks New York slots across DST, that Friday
// dispatches, and that every wrangler.toml weekday field uses names.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { dueJobs, newYorkClock } from "./src/index.js";

const names = (iso) => dueJobs(Date.parse(iso)).map((j) => j.workflow).sort().join(",");

// Winter (EST, UTC-5): 9:35 a.m. ET = 14:35 UTC.
assert.equal(names("2026-12-10T14:35:00Z"), "stock-quote-refresh.yml");
assert.equal(names("2026-12-10T14:40:00Z"), "day-trade.yml");
assert.equal(names("2026-12-10T21:35:00Z"), "paper-settlement.yml");
assert.equal(names("2026-12-10T21:10:00Z"), "day-trade.yml"); // 4:10 p.m. EST
assert.equal(names("2026-12-10T20:10:00Z"), ""); // 3:10 p.m. EST, no slot
// Summer (EDT, UTC-4): 9:35 a.m. ET = 13:35 UTC; the same wall clock fires, not the same UTC.
assert.equal(names("2026-07-15T13:35:00Z"), "stock-quote-refresh.yml");
assert.equal(names("2026-07-15T14:35:00Z"), ""); // 10:35 a.m. EDT, no slot
assert.equal(names("2026-07-15T20:35:00Z"), "paper-settlement.yml");
assert.equal(names("2026-07-15T20:10:00Z"), "day-trade.yml");
// Weekend never fires.
assert.equal(names("2026-12-12T14:40:00Z"), "");
// Friday is a trading day (2026-12-11). The old numeric cron skipped it.
assert.equal(newYorkClock(Date.parse("2026-12-11T14:40:00Z")).day, "Fri");
assert.equal(names("2026-12-11T14:35:00Z"), "stock-quote-refresh.yml");
assert.equal(names("2026-12-11T14:40:00Z"), "day-trade.yml");
assert.equal(names("2026-12-11T21:35:00Z"), "paper-settlement.yml");
assert.equal(names("2026-12-11T21:10:00Z"), "day-trade.yml"); // 4:10 p.m. EST
// The cron window (13:00-21:55 UTC) reaches the first and last slot in both seasons.
assert.equal(newYorkClock(Date.parse("2026-07-15T13:05:00Z")).hhmm, "0905");
assert.equal(newYorkClock(Date.parse("2026-12-10T21:35:00Z")).hhmm, "1635");
// Each slot fires at most once per day per workflow (no double runs in one season).
for (const [label, start] of [["EST", "2026-12-10"], ["EDT", "2026-07-15"], ["Friday", "2026-12-11"]]) {
  const seen = {};
  for (let m = 13 * 60; m < 22 * 60; m += 5) {
    const t = Date.parse(`${start}T00:00:00Z`) + m * 60000;
    for (const j of dueJobs(t)) seen[j.workflow] = (seen[j.workflow] || 0) + 1;
  }
  assert.equal(seen["day-trade.yml"], 18, label);
  assert.equal(seen["stock-quote-refresh.yml"], 14, label);
  assert.equal(seen["paper-settlement.yml"], 1, label);
}

// Cloudflare weekdays are 1=Sunday .. 7=Saturday. A digit in the weekday field
// (1-5, 2-6, 5) is rejected. Names such as MON-FRI are the form this Worker uses.
function assertNamedWeekday(cron) {
  const fields = cron.trim().split(/\s+/);
  assert.equal(fields.length, 5, cron);
  assert.equal(
    /\d/.test(fields[4]),
    false,
    `weekday must be a name such as MON-FRI (Cloudflare 1 is Sunday): ${cron}`,
  );
}
for (const bad of ["*/5 13-21 * * 1-5", "0 0 * * 5", "0 0 * * 2-6", "0 0 * * 1,5", "0 0 * * FRI,5"]) {
  assert.throws(() => assertNamedWeekday(bad), bad);
}
for (const good of ["*/5 13-21 * * MON-FRI", "*/5 13-21 * * mon-fri", "0 0 * * FRI", "*/5 * * * *", "0 0 * * MON,WED,FRI"]) {
  assertNamedWeekday(good);
}
const toml = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "wrangler.toml"), "utf8");
const cronBlocks = [...toml.matchAll(/^\s*crons\s*=\s*\[([^\]]*)\]/gm)];
assert.ok(cronBlocks.length > 0, "wrangler.toml lists a crons array");
const cronExprs = cronBlocks.flatMap((block) => [...block[1].matchAll(/"([^"]*)"/g)].map((m) => m[1]));
assert.ok(cronExprs.length > 0, "wrangler.toml crons array has a trigger");
for (const cron of cronExprs) assertNamedWeekday(cron);

console.log("ok");
