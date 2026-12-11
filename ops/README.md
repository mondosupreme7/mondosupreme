# ops/: automation as code

`ops/automation.yaml` is the single source of truth for every recurring job on
mondosupreme.com: owner bot, schedule, type (A/B/C), and the workflow file that
runs it. It records the final state after each migration PR.

## Types

| Type | Meaning | Who runs it |
| --- | --- | --- |
| A | Fully deterministic | A workflow. No LLM |
| B | Deterministic detection plus judgment | A workflow detects and writes a public file. A bot wakes only when it changes |
| C | Judgment only | A bot routine |

## Migrated

| Job | Now runs | When |
| --- | --- | --- |
| Auto-merge team PRs | `.github/workflows/auto-merge.yml`, logic in `.github/scripts/auto_merge.py` | On PR open, push, ready for review, and when the PR's other workflows finish |
| Backyard Chef upload detection | `.github/workflows/backyard-chef-detect.yml`, logic in `.github/scripts/backyard_chef_detect.py` | Daily at 12:37 and 13:37 UTC (about 8:37 a.m. New York) |
| Monthly seed-link check | `.github/workflows/planting-link-check.yml`, logic in `.github/scripts/planting_link_check.py` | 13:07 UTC on the 1st of each month, and on demand |
| Daily paper P&L scorecard | `scripts/scorecard.py`, run by `.github/workflows/paper-settlement.yml` after settlement | Weekdays after the 4:35 p.m. New York settlement |

### Auto-merge rules

- Merges a non-draft PR from the owner account, from this repo, into `main`, once every check on its head commit has passed and GitHub says it is mergeable. The merge is a squash at that exact commit.
- Never merges a PR that touches any `swing-params.json`, any `rules.md`, `.github/`, `ops/`, `workers/`, `stocks/.rerun/`, or a game folder. Those PRs get the `needs-director` label and one comment, and Director merges them.
- A failed check, a merge conflict, or a `do-not-merge` or `hold` label also leaves the PR for Director with `needs-director`.
- It uses `pull_request_target` so the rules come from `main` and a PR cannot change the rules that judge it. It never checks out or runs PR code.
- A merge made with `GITHUB_TOKEN` does not start other workflows, so the job dispatches `pages.yml` after each merge.
- Signal for Director: open PRs with the label, at `https://api.github.com/repos/mondosupreme7/mondosupreme/issues?labels=needs-director&state=open`.

### Backyard Chef pending file

`https://mondosupreme.com/ops/state/backyard-chef-pending.json` (fields: `schemaVersion`, `channelId`, `channelUrl`, `latestId`, `pendingCount`, `pending[]` with `id`, `title`, `publishedAt`, `url`). It lists channel uploads that are not in `recipes/collections/backyard-chef-index.json`, newest first. It is rewritten only when that list changes. Add a video id to `ops/state/backyard-chef-ignore.json` to drop a video that is not a recipe.

### Planting seed-link file

`https://mondosupreme.com/ops/state/planting-links.json` (fields: `schemaVersion`, `checkedAt`, `total`, `brokenCount`, `broken[]` with `plant`, `variety`, `url`, `status`, `reason`, and `unverified[]` with `plant`, `url`, `status`). It covers every `crops[].seed.url`. Broken means 404, 410, a DNS failure, or a redirect to the homepage or a search page. Out-of-stock pages are listed in `broken[]` with a reason that starts `out of stock:`, and count in `brokenCount`. 403, 429, timeouts and other errors are `unverified`, because seed shops often block bots. `checkedAt` changes only when the result changes. Gardener only needs to look when `brokenCount` is above 0.

### Paper scorecard file

`https://mondosupreme.com/stocks/scorecard.json` (fields: `schemaVersion`, `date`, `timezone`, `generatedAt`, `disclaimer`, `books` with `swing`, `day-trade` and `crypto`, and `recent[]`). Each book has `equity`, `dayPnlUsd` and `tradesClosed[]` (`symbol`, `side`, `entry`, `exit`, `rMultiple`, `pnlUsd`, `exitReason`). `day-trade` also has `ideas[]` (`symbol`, `triggered`) from that morning's pre-open plan. `recent[]` keeps the last 20 sessions. It only reads files the books already publish. A missing number is `null`. Paper only, simulated money.

## Pattern

1. A workflow runs the fixed checks on a schedule or an event.
2. When nothing needs judgment, it ends and no bot runs.
3. When something does, it writes a public file or a label. A Grok Bot `event_source` routine polls that file and runs only when it changes. No webhook and no secret is involved.

## Rules for every automation PR

- Secrets only in GitHub Actions secrets. Never print, log, commit, or show them on the site. This repo lists secret names only.
- Paper trading stays simulated. No broker, no orders.
- Never loosen the swing gates. Auto-merge refuses PRs that touch `swing-params.json` or any `rules.md`.
- No owner name or email on the site.
- Do not commit a report every day. Each commit to `main` redeploys Pages. Commit data only when it changes.
- A push or merge made with `GITHUB_TOKEN` does not start other workflows. Jobs that change the site dispatch `pages.yml` themselves.
- Scheduled minutes stay off the quarter hour. GitHub starts crowded minutes late.
- `pages.yml` uploads the whole repo root, so `ops/` is public on the site. Keep only names, plans and state here.
- `workers/cron-dispatch/` (a Cloudflare Worker that dispatches the time-sensitive paper-trading workflows) is a separate change. These jobs do not edit it or those workflows.

## Still routines, on purpose

The bot-briefing routines (nightly prep, weekly review, earnings calendar, Strategy Tester studies, designer and game fixes, the planting refresh) exist to wake a teammate bot. They stay. The buy-alert routine stays because only a bot can message the user. It should run on a change of `latestId` in `stocks/buys.json`, not on a timer.

## Keeping it in sync

Routines cannot be deployed from the repo. When a routine's schedule, trigger, or owner changes, change `ops/automation.yaml` in the same PR, and the other way round.
