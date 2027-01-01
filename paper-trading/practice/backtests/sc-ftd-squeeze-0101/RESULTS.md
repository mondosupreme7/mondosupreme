# Results: Non-S&P 500 SEC Fails-to-Deliver (FTD) Spike Forced-Buy-In Drift (`sc-ftd-squeeze-0101`)

Simulated paper-trading research only. No real brokerage accounts, no live rule changes, no swing-gate changes.
- **Data source:** Shared small-cap daily table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars from 2016-01-04, SEC FTD listed common-stock universe including delisted names, `drop_sp500=True`), joined to raw SEC CNS FTD half-month text files (`/workspace/smallcap-universe/ftd/`) with strict conservative publication lag.
- **Frozen PREREG.md sha256:** `82b9c901242c3222acb95a2076d9a5222d1f8f8cb521da4e8507a4bdc0f3e213` (committed alone before unlocking test).
- **Frozen cost model:** `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), $10k order size primary + 2x stress line + flat 0.10%/side stress line.
- **Coverage:** 100% SEC CNS FTD coverage across the universe (120/120 dev half-months, 142/142 test half-months). Delisted coverage tags: dev 2016–2019 FLAG, 2020 ok; test 2021–2026 ok.

## Verdict: **FAIL** on Untouched Test Window (2021-01-01..2026-11-30)

Despite passing all dev screens across 2016–2020 (all 5 dev years positive net, +3.213% net $10k 1x, +2.547% gross excess vs random), **V1 Primary collapsed out-of-sample on 2021–2026 (-6.095% net $10k 1x, -1.219R, LB95 -8.302%, -4.062% gross excess vs same-date random)**. All five ±1-step neighbours (V2–V6) and the $1M no-rescue sensitivity arm were also deeply negative on the test window. Post-2020 high-FTD small caps (2021–2022 meme/SPAC/dilution cohort and 2026) suffered severe post-spike declines rather than forced-buy-in squeezes.

## V1 Primary Pass-Bar Scorecard (Untouched Test: 2021-01-01..2026-11-30)

| Check | Test V1 Primary | Bar | Result |
|---|---:|---:|---|
| Trades | 2,386 (139 signal dates, 37 blocks) | >= 150 | PASS |
| Gross mean / trade | -4.205% (median -3.484%) | >= +0.400% | FAIL |
| Mean RT cost ($10k 1x) | 1.890% | frozen | — |
| Net $10k 1x mean / expectancy | -6.095% (-1.219R at r_equiv=5%) | >= +0.200R | FAIL |
| Day-clustered LB95 (net $10k 1x) | -8.302% | > 0% | FAIL |
| Non-overlapping 40d block LB95 | -7.363% (mean -4.723%, 37 blocks) | > 0% | FAIL |
| Net $10k 2x stress | -7.986% | > 0% | FAIL |
| Net flat 0.10%/side stress | -4.405% | > 0% | FAIL |
| Positive quarters (net $10k 1x) | 6/24 (25.0%) | > 50% | FAIL |
| Gross excess vs same-date random | -4.062% (0th pct of 200 seeds; random -0.142%) | >= +0.400% | FAIL |
| Net excess vs same-date random ($10k 1x) | -5.952% | >= +0.400% | FAIL |
| Gross excess vs SPY (same timing) | -5.603% (SPY +1.399%) | >= +0.400% | FAIL |
| Jul 2025–Nov 2026 sub-window (net $10k 1x) | -1.983% (n=464, gross +0.025%, 2x -3.991%) | > 0% | FAIL |
| ±1-step neighbours (V2–V6) positive | 0/5 positive (-3.523% to -8.037% net) | all > 0% | FAIL |

## Report Metrics & Risk Audits (Test V1 Primary, 2021–2026)
- **Win rate:** 37.2% (net $10k 1x) | **Avg win:** +17.22% | **Avg loss:** -19.89% | **Profit factor:** 0.51
- **Max drawdown (net $10k cohort curve):** -76.6% | **Avg hold:** 39.60 sessions | **Delisted exits:** 40
- **Worst losing streak:** 20 consecutive losing trades (peak-to-trough compounded -99.9%)
- **Top-1%-trimmed net $10k 1x mean:** -7.393%
- **By year (V1 Primary, test):**
  - 2021: n=794, gross -7.659%, net $10k 1x -9.709%, net 2x -11.758%
  - 2022: n=468, gross -9.278%, net $10k 1x -11.376%, net 2x -13.474%
  - 2023: n=248, gross +0.762%, net $10k 1x -0.660%, net 2x -2.082%
  - 2024: n=306, gross +0.677%, net $10k 1x -0.699%, net 2x -2.074%
  - 2025: n=268, gross +3.794%, net $10k 1x +1.783%, net 2x -0.227%
  - 2026: n=302, gross -3.385%, net $10k 1x -5.335%, net 2x -7.285%

## All Pre-Registered Variants (Test 2021-01-01..2026-11-30)

| Variant | Params (ratio / days / hold) | Trades | Gross | Net $10k 1x | Net $10k 2x | Net 0.10%/side | LB95 | +Quarters | Jul 25–Nov 26 Net |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **V1_primary** | **0.50 / 3 / 40d** | **2,386** | **-4.205%** | **-6.095%** | **-7.986%** | **-4.405%** | **-8.302%** | **6/24** | **-1.983%** |
| V2_ratio35 | 0.35 / 3 / 40d | 3,830 | -3.712% | -5.570% | -7.429% | -3.912% | -7.667% | 7/24 | -1.455% |
| V3_ratio75 | 0.75 / 3 / 40d | 1,340 | -5.056% | -6.962% | -8.868% | -5.256% | -9.431% | 8/24 | -3.870% |
| V4_hold20 | 0.50 / 3 / 20d | 2,404 | -1.608% | -3.523% | -5.439% | -1.808% | -5.121% | 6/24 | -2.569% |
| V5_hold60 | 0.50 / 3 / 60d | 2,368 | -6.146% | -8.037% | -9.928% | -6.346% | -10.807% | 7/24 | -1.492% |
| V6_days2 | 0.50 / 2 / 40d | 2,491 | -4.031% | -5.898% | -7.766% | -4.231% | -8.072% | 6/24 | -1.905% |
| V1_sens1m (no-rescue) | 0.50 / 3 / 40d ($1M) | 3,404 | -4.538% | -6.560% | -8.582% | -4.738% | -8.945% | 6/24 | -2.689% |

## Dev Reference (2016–2020, V1 Primary)
- Trades: 1,427 (115 signal dates, 31 non-overlapping 40d blocks); gross +4.577%, net $10k 1x +3.213% (+0.643R), net $10k 2x +1.848%, LB95 +0.069%, 14/20 positive quarters, gross excess vs random +2.547% (net +1.182%), all 5 dev years positive net.
