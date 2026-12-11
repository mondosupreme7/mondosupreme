# cron-dispatch

A free Cloudflare Worker (`mondosupreme-cron-dispatch`) that starts the time-sensitive
paper-trading workflows on time. GitHub's own `schedule:` crons can start 5 to 30 minutes
late. Cloudflare cron triggers fire on the minute. The Worker only asks GitHub to run a
workflow that already exists on `main` (`workflow_dispatch`). It never touches market data,
broker keys, rules or orders. Paper trading, simulated money only.

## What it dispatches (New York time, weekdays)

| Workflow | Slots (ET) |
| --- | --- |
| `day-trade.yml` (step `auto`) | 9:05, 9:15, 9:40, 9:50, 10:00, 10:30, 11:00, 11:30, 12:00, 12:55, 1:10, 1:30, 2:00, 3:00, 3:30, 3:55, 4:10, 4:30 p.m. |
| `stock-quote-refresh.yml` (`respect_hours=true`) | 9:35 a.m., then every 30 min to 4:00 p.m. |
| `paper-settlement.yml` | 4:35 p.m. |

The workflows handle NYSE holidays and early closes themselves and exit 0 when nothing is due.
The day-trade steps are clock-gated in `stocks/day-trade/engine/scripts/dtlib.py`, so an extra
slot is a no-op. Not covered: `stock-screener.yml` (its close scan has later backup crons and a
late start is harmless) and `crypto-refresh.yml` (a 00:15 UTC mark, not clock-critical).

## Daylight saving

One trigger: `*/5 13-21 * * MON-FRI` (UTC). It wakes every 5 minutes over a window that holds
the whole session in both EST and EDT. The code converts the scheduled time to
`America/New_York` and fires only the slots above, so there is never a second set of
crons and never a double run. `node test.mjs` checks both seasons, and it checks that a
Friday clock still dispatches.

Cloudflare numbers the weekday field `1` = Sunday through `7` = Saturday, so Friday is `6`
and `1-5` is Sunday through Thursday. GitHub Actions uses POSIX numbering, `0` = Sunday
through `6` = Saturday, and its schedule docs use `1-5` for Monday through Friday. The same
characters mean different days on the two systems. This Worker writes `MON-FRI`. The backup
crons in the GitHub workflows stay numeric `1-5`, which is Monday through Friday on GitHub.
`node test.mjs` reads every `crons` array in `wrangler.toml` and fails if a weekday field
contains a digit. CI runs that file from the `ci-gate` job.

## Backups left on GitHub

`day-trade.yml` keeps `29 20` and `29 21` (the 4:05-4:45 p.m. review) and `paper-settlement.yml`
keeps `45 21`. All are idempotent, so a Worker outage still gets the close review and the
settlement. Everything else has no GitHub schedule now.

## Secret and deploy

- Secret: `GH_DISPATCH_TOKEN`, a fine-grained GitHub token with Actions read/write on
  `mondosupreme7/mondosupreme` only. It lives only as a Cloudflare Worker secret, never in the
  repo. Rotate with `npx wrangler secret put GH_DISPATCH_TOKEN`.
- Deploy: `cd workers/cron-dispatch && npx wrangler deploy` (account login required).
- Logs show only `dispatch <workflow> -> <status>`; 204 is success. 401/403 means the token
  expired or lost access; 422 means the workflow lacks `workflow_dispatch` or an input.
- Cost: free plan (1 of 5 cron triggers, about 108 invocations a day).

## Changing a time

Edit `slots` in `src/index.js` (ET, `HHMM`, on a 5-minute mark), update `test.mjs`, redeploy.
Keep the cron weekday as names (`MON-FRI`). A numeric weekday fails `test.mjs`.
