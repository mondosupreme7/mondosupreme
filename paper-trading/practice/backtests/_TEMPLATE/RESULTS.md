# Results: <study title> (<study-id>)

Outcome: PASS | SKIP <CODE> | FAIL <CODE> — <metric> = <value>

<!-- Required: choose exactly one of PASS, SKIP <CODE>, or FAIL <CODE>, and give the decisive metric and value.
Example: Outcome: SKIP COST — dev net excess vs random = -0.331%
On a pass, still report the primary metric and value. -->

Date: <YYYY-MM-DD> ET. Simulated paper money only. Not a live rule change.
Pre-registration sha256: <sha256, or "not frozen; stopped at dev">. Data source and feed: <source and feed>.
If this is a replay of a rule on past prices rather than a live paper record, state that here.

## Family variant count

- This study: <n>. Prior and scout variants: <n>. Other variants the same day: <n>. Total family variants: <n>.

## Development results and gates

| Gate | Required | Full dev | Dev excluding 2020 | Result |
| --- | --- | --- | --- | --- |
| Coverage, including delisted names | ≥ 90%, or passing loser bound | <value> | <value> | <pass/fail> |
| Gross excess vs same-date random control | ≥ +0.5% on quick look; never ≤ 0 | <value> | <value> | <pass/fail> |
| Gross return / net excess after costs | ≥ 0.40% / ≥ 0.40% | <value> | <net result > 0 and beats control> | <pass/fail> |
| MDE IR | ≤ 0.8 | <value> | <value> | <pass/fail> |

- **Ex-2020 dev gate:** <PASS/FAIL>; net excluding 2020 = <value>; excess vs same-date random control excluding 2020 = <value>.
- **Same-date random control:** <universe, timing, number of draws and seed>.

## Test scorecard

If the study was skipped, write "Test not run; test window untouched." and give the stopping reason.

| Check | Required | V1 primary | Result |
| --- | --- | --- | --- |
| Independent trades | ≥ 150 | <value; method> | <pass/fail> |
| Net expectancy | ≥ +0.2R | <value> | <pass/fail> |
| Day-clustered 95% lower bound | > 0 | <value> | <pass/fail> |
| Stress cost 0.10% per side | > 0 | <value> | <pass/fail> |
| Positive quarters | > 50% | <x/y> | <pass/fail> |
| Same-date random control | strategy beats control; net excess after costs ≥ 0.40% | <strategy; control; excess> | <pass/fail> |
| ±1-step neighbours | all positive net | <V2 … Vn> | <pass/fail> |
| Walk-forward | pooled out-of-sample net > 0 | <value> | <pass/fail> |

## All variants

| ID | Role | Trades | Gross | Net | Expectancy (R) | Excess vs control | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | Primary | <value> | <value> | <value> | <value> | <value> | <value> |

## Report metrics and risk audits

| Metric | Value |
| --- | --- |
| Total return | <value> |
| CAGR | <value> |
| Max drawdown | <value> |
| Win rate | <value> |
| Average win vs average loss | <value> |
| Profit factor | <value> |
| Trade count | <value> |
| Average hold time | <value> |
| Buy-and-hold over the same period | <value> |
| Worst losing streak and its peak-to-trough | <value> |

For swing studies: report gap-through stops refilled at the open, trades held through earnings, and the pre-declared exit-1-day-before and stay-out-2-days variants. Mark items not computed as "not computed"; do not invent values.

## Decision and kill condition

- <PASS: send to Director for approval; nothing changes live rules automatically. SKIP/FAIL: closed; no rescue variants.>
- **Kill condition:** <triggered condition, or the frozen forward-test kill condition and stop date>.
- Add the closed entry to paper-trading/practice/STUDY-QUEUE.md through the shared queue process. A study-record PR changes only its own backtests/<study-id>/ folder.
