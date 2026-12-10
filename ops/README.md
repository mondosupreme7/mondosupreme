# ops/: automation as code

`ops/automation.yaml` is the single source of truth for every recurring job on
mondosupreme.com: owner bot, schedule, type (A/B/C), and the workflow file that
runs it. This folder is docs only. No workflow changed in the PR that added it.

## Why

Bot routines cost credits every time they wake, even when nothing changed. Most of
what they do first is a fixed check. A GitHub Actions workflow does a fixed check
for free (the repo is public), is versioned, and is reviewed like any other code.
The bot should wake only when the check finds something that needs judgment.

## Types

| Type | Meaning | Who runs it |
| --- | --- | --- |
| A | Fully deterministic | A workflow. No LLM |
| B | Deterministic detection plus judgment | A workflow detects and reports. A bot wakes only on a flag |
| C | Judgment only | A bot routine |

## What exists today

Eleven workflows, all deterministic and already free: the paper day-trade engine
(`day-trade.yml`), the swing settlement and screener, the quote and crypto
refreshes, the daily recipe pool, local events, cruise positions, the planting
link check and schema check, and the Pages deploy. The day-trade engine already
computes plans, intraday fills, the end-of-day review, and the process score. So
several bot routines (scorecard, buy alerts, Sunday calendar) repeat work a
workflow has already done. See `existing_workflows` in the yaml.

## The pattern: detect, then wake only on a flag

1. A workflow runs the fixed checks on a schedule or on a push.
2. If nothing is flagged, it ends. No bot runs and nothing is posted.
3. If something is flagged, it writes one labeled GitHub issue (or an artifact)
   and POSTs a short summary to a Grok Bot routine with a webhook trigger.
4. That routine wakes Director, who briefs the owner bot.

The webhook URL and key come from the routine panel. The user adds them as GitHub
Actions secrets (names are in the yaml). Nobody ever pastes them into chat, a
file, or a log.

## Ranked plan

Savings are bot wakes per week, estimated. "Weight" is the relative cost of one
run (low 1, med 2, high 4).

| Rank | Job | Type | Wakes/wk now | After | Weight |
| --- | --- | --- | --- | --- | --- |
| 1 | J05 Buy alerts | A | N polls (~65 if 30-min polls) | ~4 real buys | low |
| 2 | J03 Auto-merge | A | ~20 | ~1 | med |
| 3 | J06 Usability sweep (Playwright, axe, links) | B | 7 | ~1.5 | high |
| 4 | J01 Backyard Chef detection | B | 7 | ~2 | med |
| 5 | J08 Scorecard | A | 5 | ~1 | med |
| 6 | J11 Game QA | B | 7 | ~2 | high |
| 7 | J09 Weekly review | B | 1 | 1 (shorter) | med |
| 8 | J10 Sunday calendar | A | 1 | 0 | low |
| 9 | J07 Nightly prep | B | 5 | 5 now, 2-3 later | med |
| 10 | J04 Planting refresh | B | 0.23 | 0.1 | med |
| keep | J12 Strategy Tester weekly study | C | 1 | 1 | high |

Delete outright (Phase 0, no code): J02 daily improvements (overlaps J06, and WD
has answered "already on main" for stale briefs), J13 Strategy Tester daily
review (about one trade a day is noise against a 150-trade pass bar, and J08
flags cover it), and the two paused routines P1 and P2 (superseded by J05 and
J09). That removes about 12 bot runs a week.

## Rules for every automation PR

- Secrets only in GitHub Actions secrets. Never print, log, commit, or show them
  on the site. No `set -x` or debug logging in a job that holds a secret. Fork PRs
  get no secrets and `pull_request_target` never runs PR code.
- Paper trading stays simulated. No broker, no orders.
- Never loosen the swing gates. No job may edit `scripts/swing-params.json` or
  `stocks/day-trade/engine/rules.md`. The auto-merge guard refuses such PRs.
- No owner name or email on the site.
- Do not commit a report every day. Each commit to `main` redeploys Pages. Use
  Actions artifacts and one open issue, and commit data only when it changes.
- A push made with `GITHUB_TOKEN` does not start other workflows. Jobs that change
  the site deploy it themselves, as the existing workflows do. J03 needs the same
  fix for merges (see its `caveat`).
- Scheduled minutes stay off the quarter hour. GitHub starts crowded minutes late.
- `pages.yml` uploads the whole repo root, so `ops/` is public on the site. Keep
  only names and plans here. A later PR can exclude it from the artifact.

## Keeping it in sync

Routines cannot be deployed from the repo. When a routine's schedule, trigger, or
owner changes, change `ops/automation.yaml` in the same PR, and the other way
round. Each migration PR flips that job's `status` to `done`, sets its `workflow`,
and records the measured wakes per week.
