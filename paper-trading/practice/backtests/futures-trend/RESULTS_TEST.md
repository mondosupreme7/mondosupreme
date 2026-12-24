A1 net Sharpe on test 2016-01..2026-11: **0.160** at 0.05% + 1 tick, **0.051** at 0.10% + 1 tick. Random-sign percentile: **90.8th** at 0.05% + 1 tick, below the 95th-percentile bar (0.233). Overall: **FAIL**.
Roll QA (test window): **96.75%** of 953 rolls identified (3.25% unidentified; 45.1% confirmed by a price gap or volume switch); gate passes. Coverage: all 16 markets present through 2026-11-30; missing ^GSPC sessions at most **0.66%** (NG=F; others <= 0.26%).

# RESULTS_TEST: futures trend study (PR #315), single official test run 2016-01..2026-11

Run Thu 2026-12-24 11:49 AM ET, `python3 study.py --run test --test`, exit 0. PREREG.md sha256 f8eb8608…f61ea (incl. Amendments 1 and 2); study.py sha256 c548ea0e…da6eb0, both identical to branch futures-trend-study at b58f2c54 (study.py unchanged since 9371825). 24/24 synthetic tests passed beforehand. One execution; no reruns, re-cuts or tuning.

## Section 10 pass bar (primary A1 only; every item must pass)
| Item | Rule | Test value | Result |
|---|---|---|---|
| Roll gate (kill) | <= 10% of test rolls unidentified | 3.25% | PASS |
| 1. Rebalances | >= 120 monthly rebalances | 131 | PASS |
| 2. Net Sharpe | >= 0.40 at 0.05% + 1 tick | 0.160 | **FAIL** |
| 3. Day-clustered LB95 | mean daily excess LB95 > 0 (base) | -7.61e-5 | **FAIL** |
| 4. Positive at verdict floor | total net > 0 at 0.10% + 1 tick | +1.46% | PASS |
| 5. Most quarters positive | > half of quarters (base) | 25 / 44 | PASS |
| 6. Recent check | Jul 2025-Nov 2026 total net > 0 (base) | +2.76% (0.10%: +2.00%) | PASS |
| 7a. Control: long-only | A1 net Sharpe > long-only, 0.05% + 1 tick | 0.160 vs 0.272 | **FAIL** |
| 7b. Control: random sign | A1 net Sharpe > 95th pct of 1,000 draws (Amend. 2) | 0.160 vs 0.233 (90.8th pct; median -0.264) | **FAIL** |
| 7c. Control: 60/40 SPY/IEF | A1 net Sharpe > 60/40, 0.05% + 1 tick | 0.160 vs 0.950 | **FAIL** |
| 8a. Walk-forward halves | both test halves positive (base) | +3.04% / +4.33% | PASS |
| 8b. Neighbours | lb 9, lb 15, vol 40, vol 90 positive (base) | +9.76%, +3.88%, +5.56%, +6.73% | PASS |
| Amendment 1 | no flip (Sharpe or mean excess <= 0 at 0.10%) in either ±1-day shift, test or recent | no flips | PASS |

**Verdict: FAIL** (kill condition, section 12). Items 2, 3 and 7 fail. Section 13 multiple-testing note: not applicable, since this is not a marginal pass.

## Variants, neighbours and controls (test window)
Net Sharpe at 0.05% / 0.10% / 0.15% per side, each plus 1 tick. Total = cumulative net return. A2-A6 are reported only, not promoted.

| Run | Sharpe 0.05% | Sharpe 0.10% | Sharpe 0.15% | Total 0.05% | Total 0.10% | LB95 day | Quarters + |
|---|---|---|---|---|---|---|---|
| **A1 (primary)** 12m sign, monthly | 0.160 | 0.051 | -0.058 | +7.50% | +1.46% | -7.6e-5 | 25/44 |
| A2 3m sign | 0.248 | 0.120 | -0.008 | +12.98% | +5.37% | -6.0e-5 | 23/44 |
| A3 avg 1/3/12m signs | 0.185 | 0.070 | -0.045 | +8.13% | +2.35% | -6.1e-5 | 24/44 |
| A4 12m sign, weekly | -0.043 | -0.222 | -0.399 | -2.55% | -9.57% | -10.5e-5 | 23/44 |
| A5 vol-scaled signal | 0.216 | 0.136 | 0.056 | +9.66% | +5.59% | -5.3e-5 | 23/44 |
| A6 A1 + 10% vol overlay | 0.102 | -0.026 | -0.154 | +5.94% | -10.68% | -22.6e-5 | 23/44 |
| Neighbour lb 9 | 0.214 | 0.092 | -0.030 | +9.76% | +3.47% | -6.7e-5 | 25/44 |
| Neighbour lb 15 | 0.095 | -0.011 | -0.116 | +3.88% | -1.84% | -9.0e-5 | 21/44 |
| Neighbour vol 40 | 0.127 | 0.005 | -0.117 | +5.56% | -0.96% | -8.2e-5 | 26/44 |
| Neighbour vol 90 | 0.145 | 0.038 | -0.070 | +6.73% | +0.75% | -8.0e-5 | 25/44 |
| Control: long-only equal-risk | 0.272 | 0.199 | 0.125 | +15.97% | +10.92% | -6.7e-5 | 28/44 |
| Control: 60/40 SPY/IEF | 0.950 | 0.949 | 0.948 | +159.89% | +159.58% | +12.3e-5 | 32/44 |
| Control: random sign (1,000 draws) | median -0.264; 95th pct **0.233** | | | | | | |

At 0.15% + 1 tick, A1's net Sharpe is -0.058. A1 turns negative between 0.10% and 0.15%.

## Recent check, Jul 2025-Nov 2026 (A1)
Sharpe 0.501 / 0.369 / 0.237 at 0.05% / 0.10% / 0.15% + 1 tick; total +2.76% (base), +2.00% (0.10%). Random-sign percentile 88.3rd (95th pct 0.920). Sign check only (MDE 2.35).

## Amendment 1: ±1-day calendar roll shifts (A1)
| Window | Run | Sharpe 0.05% | Sharpe 0.10% | Mean daily excess 0.10% | Total 0.10% |
|---|---|---|---|---|---|
| Test | Primary (detected rolls) | 0.160 | 0.051 | +0.93e-5 | +1.46% |
| Test | Shift -1 day | 0.209 | 0.109 | +2.18e-5 | +4.99% |
| Test | Shift +1 day | 0.215 | 0.112 | +2.19e-5 | +4.96% |
| Recent | Primary | 0.501 | 0.369 | +5.86e-5 | +2.00% |
| Recent | Shift -1 day | 0.702 | 0.575 | +9.21e-5 | +3.24% |
| Recent | Shift +1 day | 0.566 | 0.459 | +8.69e-5 | +3.02% |

## Mechanical fixes and notes
- No crash and no mechanical fix. The launch was checked first with `--help` and the guard (`--run test` without `--test` is refused, exit 2); /usr/bin/time was not used. One execution produced results.
- No code or parameter changes.
- Reporting extraction (not a rerun): the output stores only the random-sign median and 95th percentile, so the seeded draws were regenerated with the same code path and seed to get A1's percentile. The regenerated median and 95th percentile match the official output exactly in both windows.
- Data note: the saved Yahoo files run to 2026-12-17 (the PREREG section 4 download end). study.py scores only through 2026-11-30; the last test-window roll is 2026-11-27. December sessions come after every scored day, and ratio back-adjustment only rescales price levels, so they do not change any scored return.
- The dev roll gate rebuilt inside this run counts 1,315 dev rolls (vs 1,313 in the dev QA), unidentified 3.19%; still passes.

Raw output: results/raw/ (gitignored).
