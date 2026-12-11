// node workers/cron-dispatch/test.mjs : checks the New York slot logic across DST.
import assert from "node:assert/strict";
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
// The cron window (13:00-21:55 UTC) reaches the first and last slot in both seasons.
assert.equal(newYorkClock(Date.parse("2026-07-15T13:05:00Z")).hhmm, "0905");
assert.equal(newYorkClock(Date.parse("2026-12-10T21:35:00Z")).hhmm, "1635");
// Each slot fires at most once per day per workflow (no double runs in one season).
for (const [label, start] of [["EST", "2026-12-10"], ["EDT", "2026-07-15"]]) {
  const seen = {};
  for (let m = 13 * 60; m < 22 * 60; m += 5) {
    const t = Date.parse(`${start}T00:00:00Z`) + m * 60000;
    for (const j of dueJobs(t)) seen[j.workflow] = (seen[j.workflow] || 0) + 1;
  }
  assert.equal(seen["day-trade.yml"], 18, label);
  assert.equal(seen["stock-quote-refresh.yml"], 14, label);
  assert.equal(seen["paper-settlement.yml"], 1, label);
}
console.log("ok");
