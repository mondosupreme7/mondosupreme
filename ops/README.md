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
| Auto-merge team PRs | `.github/workflows/auto-merge.yml`, logic in `.github/scripts/auto_merge.py` | When the PR's other workflows finish |
| Backyard Chef upload detection | `.github/workflows/backyard-chef-detect.yml`, logic in `.github/scripts/backyard_chef_detect.py` | Daily at 12:37 and 13:37 UTC (about 8:37 a.m. New York) |
| Monthly seed-link check | `.github/workflows/planting-link-check.yml`, logic in `.github/scripts/planting_link_check.py` | 13:07 UTC on the 1st of each month, and on demand |
| Daily paper P&L scorecard | `scripts/scorecard.py`, run by `.github/workflows/paper-settlement.yml` after settlement | Weekdays after the 4:35 p.m. New York settlement |

### Auto-merge rules

- Merges a non-draft PR from the owner account, from this repo, into `main`, once every check on its head commit has passed, the `ci-gate` check has concluded success on that head, and GitHub says it is mergeable. If `ci-gate` has not reported or is still running, it waits for a later run. If `ci-gate` finished with anything other than success, the PR gets `needs-director`. The merge is a squash at that exact commit.
- Never merges a PR that touches any `swing-params.json`, any `rules.md`, `.github/`, `ops/`, `workers/`, `stocks/.rerun/`, or a game folder. Those PRs get the `needs-director` label and one comment, and Director merges them.
- A failed check, a merge conflict, or a `do-not-merge` or `hold` label also leaves the PR for Director with `needs-director`.
- It uses `workflow_run` so the rules come from `main` and a PR cannot change the rules that judge it. It never checks out or runs PR code. GitHub blocks `pull_request_target` by default on this public repository unless an Actions event policy allows it.
- A merge made with `GITHUB_TOKEN` does not start other workflows, so the job dispatches `pages.yml` after each merge.
- Signal for Director: open PRs with the label, at `https://api.github.com/repos/mondosupreme7/mondosupreme/issues?labels=needs-director&state=open`.

### Backyard Chef pending file

`https://mondosupreme.com/ops/state/backyard-chef-pending.json` (fields: `schemaVersion`, `channelId`, `channelUrl`, `latestId`, `pendingCount`, `pending[]` with `id`, `title`, `publishedAt`, `url`). It lists channel uploads that are not in `recipes/collections/backyard-chef-index.json`, newest first. It is rewritten only when that list changes. Add a video id to `ops/state/backyard-chef-ignore.json` to drop a video that is not a recipe.

### Planting seed-link file

`https://mondosupreme.com/ops/state/planting-links.json` (fields: `schemaVersion`, `checkedAt`, `total`, `brokenCount`, `broken[]` with `plant`, `variety`, `url`, `status`, `reason`, and `unverified[]` with `plant`, `url`, `status`). It covers every `crops[].seed.url`. Broken means 404, 410, a DNS failure, or a redirect to the homepage or a search page. Out-of-stock pages are listed in `broken[]` with a reason that starts `out of stock:`, and count in `brokenCount`. 403, 429, timeouts and other errors are `unverified`, because seed shops often block bots. `checkedAt` changes only when the result changes. Gardener only needs to look when `brokenCount` is above 0.

### Paper scorecard file

`https://mondosupreme.com/stocks/scorecard.json` (fields: `schemaVersion`, `date`, `timezone`, `generatedAt`, `disclaimer`, `books` with `swing`, `day-trade` and `crypto`, and `recent[]`). Each book has `equity`, `dayPnlUsd` and `tradesClosed[]` (`symbol`, `side`, `entry`, `exit`, `rMultiple`, `pnlUsd`, `exitReason`). `day-trade` also has `ideas[]` (`symbol`, `triggered`) from that morning's pre-open plan. `swing` and `day-trade` also carry `riskMetrics` over all closed trades to date: `tradeCount`, `meanR` with a day-clustered `ci95R`, `profitFactor`, `sharpe`, `maxDrawdownUsd` / `maxDrawdownPct`, `backtestExpectancyR`, `liveMinusBacktestR` and `status` (`unproven` under 150 trades; `day-trade` also has `bySetup`). The backtest figure comes from `paper-trading/practice/backtests/reference_expectancy.json`. `recent[]` keeps the last 20 sessions. It only reads files the books already publish. A missing number is `null`. Paper only, simulated money.

### CI gate

`.github/workflows/ci.yml` runs on every pull request into `main` (no path filters) and on demand. Its single job is named `ci-gate`. It has read-only permissions, uses `pull_request`, and needs no secrets. The checks are in `.github/scripts/ci_gate.py`, which also runs locally with `python3 .github/scripts/ci_gate.py`:

- the ops tests (`python3 -m unittest discover -s .github/scripts -p 'test_*.py'`)
- every `scripts/test_*.py`, `scripts/test_*.mjs`, the day-trade engine tests, and `workers/cron-dispatch/test.mjs`
- `planting/plants.json` schema, when that file or its validator changed
- every tracked `*.json` file parses
- every tracked `*.html` file has a doctype, `<html>` and `</body>`, and balanced tags
- every tracked `*.js` and `*.mjs` file passes `node --check`

On `pull_request` only, a following step fetches `origin/main` and runs `python3 ops/check_asset_versions.py --base origin/main`. If the PR changes a file listed in `sw.js` SHELL, a `?v=` key in a SHELL entry or in HTML that loads a SHELL asset, or `sw.js` itself, the numeric CACHE version in the PR `sw.js` must be strictly greater than CACHE on the tip of `origin/main`. A missing base, a first commit, or no changes passes. `workflow_dispatch` skips that step.

Every step runs and reports, so one failure does not hide another. The whole gate takes a few seconds.

### Rollback

Actions tab → **Rollback** → **Run workflow**.

- `sha`: the commit to undo. Leave it empty to undo the newest commit on `main` that was not made by `github-actions[bot]` or `mondosupreme-data-bot[bot]`, which is the newest merged change. After a rollback that commit is already reverted, so running it again with an empty `sha` stops and says so. Give the earlier commit's `sha` to undo that one.
- `to_before`: off undoes only `sha`. On undoes `sha` and every commit after it, so `main` returns to the state just before `sha`.
- `reason`: optional note, added to the revert commit message.

The job runs `git revert --no-edit`, commits as `mondosupreme-data-bot[bot]`, pushes to `main`, and that push starts `pages.yml`. It never force-pushes. A revert conflict, a merge commit, or an already reverted commit stops the job with an error and pushes nothing. Data commits made after the bad change are reverted too when `to_before` is on; the next scheduled data run writes fresh data.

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
- A push or merge made with `GITHUB_TOKEN` does not start other workflows, so auto-merge dispatches `pages.yml` after each merge.
- Every job that pushes to `main` pushes as the `mondosupreme-data-bot` GitHub App (token from `actions/create-github-app-token`, repo variable `APP_CLIENT_ID`, secret `APP_PRIVATE_KEY`). The App is the only actor a branch rule lets bypass the required `ci-gate` check. App pushes do start push-triggered workflows, so `crypto-refresh.yml` and `paper-settlement.yml` skip pushes whose actor is `mondosupreme-data-bot[bot]`. No data job deploys the site or dispatches `pages.yml`: the App push starts `pages.yml`, which deploys it. The exception is day-trade, whose commit message has `[skip ci]`, so it still deploys itself in a separate deploy job. `pages.yml` uploads in a `build` job and deploys in a `deploy` job, because `deploy-pages` can miss an artifact uploaded moments earlier in the same job.
- Scheduled minutes stay off the quarter hour. GitHub starts crowded minutes late.
- `pages.yml` uploads the whole repo root, so `ops/` is public on the site. Keep only names, plans and state here.
- `workers/cron-dispatch/` (a Cloudflare Worker that dispatches the time-sensitive paper-trading workflows) is a separate change. These jobs do not edit it or those workflows.

## Still routines, on purpose

The bot-briefing routines (nightly prep, weekly review, earnings calendar, Strategy Tester studies, designer and game fixes, the planting refresh) exist to wake a teammate bot. They stay. The buy-alert routine stays because only a bot can message the user. It should run on a change of `latestId` in `stocks/buys.json`, not on a timer.

## Keeping it in sync

Routines cannot be deployed from the repo. When a routine's schedule, trigger, or owner changes, change `ops/automation.yaml` in the same PR, and the other way round.
