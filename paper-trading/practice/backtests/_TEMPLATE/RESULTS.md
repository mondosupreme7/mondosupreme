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

## Adopted study gates (effective for new pre-registrations from Jan 1, 2027)

See ../../METHODOLOGY.md §8. These add to the existing gates above.

### Adopted dev gates — P4 and P2 (Jan 1, 2027, Director)

- [ ] **P4 median excess:** dev median excess > 0 vs the equal-weight universe / same-date control. Control used: <equal-weight universe / same-date control>. Median excess = <value>.
- [ ] **P4 10%-trimmed excess:** dev 10%-trimmed excess > 0 vs the equal-weight universe / same-date control. Control used: <equal-weight universe / same-date control>. 10%-trimmed excess = <value>.
- [ ] **P4 ex-2020 net excess:** dev ex-2020 net excess > 0. Ex-2020 net excess = <value>.
- [ ] **P2 calendar-time Newey–West (holds ≥ 10 trading days):** NW LB95 > 0. NW LB95 = <value>; NW t-stat = <value> (report t; t > 3 is not required yet).
- [ ] **P2 non-overlapping blocks (holds ≥ 10 trading days):** non-overlapping block LB95 > 0. Block LB95 = <value>; number of blocks = <n>.
- For holds shorter than 10 trading days, mark the two P2 items "N/A — hold < 10 trading days".

### Report-only metrics — P1 and P3 (every dev pass)

P1 and P3 are report-only and do not block, pending Director's review around Jan 15, 2027.

| Metric | Trial count | Value |
| --- | --- | --- |
| P1 DSR — cumulative raw N | <N> | <DSR> |
| P1 DSR — cumulative effective N | <N_eff> | <DSR> |
| P1 DSR — per-family/month N | <family / month; N> | <DSR> |
| P3 CSCV PBO | <number of variants> | <PBO> |

If the study failed dev, mark P1 and P3 "not computed; dev failed" unless they were computed.

### Trial logging — P5 adopted (Jan 1, 2027, Director)

Every trial and pre-screen cell (Tester and Scout) must be appended to `paper-trading/practice/TRIAL-LOG.csv`.

- [ ] **TRIAL-LOG rows appended:** <n> rows appended by this study (Tester: <n>; Scout pre-screen cells: <n>); cumulative rows: <N>.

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
