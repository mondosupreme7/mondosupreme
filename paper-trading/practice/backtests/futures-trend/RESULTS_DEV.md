A1 net Sharpe at 0.10% + 1 tick: **0.237**. Random-sign percentile: **99.8th** at 0.05% + 1 tick (99.2nd at 0.10%). Dev screen: **PASS**.
Roll QA: **96.80%** of 1,313 dev rolls identified (95.68% of 347 rolls in 2001-04); gate passes. Data coverage: all 16 markets present through 2015-12-31; missing ^GSPC sessions in dev at most **0.90%** (6B=F; 6J=F 0.66%, others <= 0.48%).

# RESULTS_DEV: futures trend study (PR #315), dev window 2001-01..2015-12

Single official dev run, Thu 2026-12-24 11:43 AM ET, `python3 study.py --run dev` (no `--test`; all series cut before 2016-01-01 at load). PREREG.md sha256 f8eb8608…f61ea (incl. Amendments 1 and 2); study.py sha256 c548ea0e…da6eb0, both identical to branch futures-trend-study at 9371825. 24/24 synthetic tests passed beforehand. No reruns, re-cuts or tuning. The test window was not run and stays untouched.

## Dev screen and pass-bar items on dev
The dev screen (section 11) decides whether the study continues. The section 10 pass bar is judged only on the single test run; the dev values below are reported for information.

| Item | Rule | Dev value | Result |
|---|---|---|---|
| Dev screen: Sharpe | A1 net Sharpe > 0.10 at 0.10% + 1 tick | 0.237 | PASS |
| Dev screen: roll gate | <= 10% rolls unidentified, overall and 2001-04 | 3.20% / 4.32% | PASS |
| Dev screen: rebalances | >= 75 monthly rebalances | 180 | PASS |
| 1. Rebalances | >= 120 | 180 | PASS |
| 2. Net Sharpe | >= 0.40 at 0.05% + 1 tick | 0.348 | FAIL |
| 3. Day-clustered LB95 | mean daily excess LB95 > 0 (base) | -0.0000241 | FAIL |
| 4. Positive at verdict floor | total net > 0 at 0.10% + 1 tick | +14.08% | PASS |
| 5. Most quarters positive | > half of quarters (base) | 30 / 60 | FAIL |
| 6. Recent check | Jul 2025-Nov 2026 positive | not evaluated (needs 2016+ data; test run only) | n/a |
| 7. Beats controls | all three, net Sharpe at 0.05% + 1 tick | beats random-sign 95th pct (0.348 > 0.036); loses to long-only (0.557) and 60/40 (0.646) | FAIL |
| 8a. Walk-forward halves | both dev halves positive (base) | +16.95% / +4.28% | PASS |
| 8b. Neighbours | lb 9, lb 15, vol 40, vol 90 positive (base) | +10.3%, +21.9%, +21.2%, +31.6% | PASS |
| Amendment 1 | no flip (Sharpe or mean excess <= 0 at 0.10%) in either ±1-day shift | no flips | PASS |

**Verdict:** dev screen PASS, so the study is not stopped. Several test-bar items are already weak on dev (Sharpe 0.35 vs 0.40, LB95 below 0, half the quarters positive, trails long-only and 60/40). Stopped here as instructed; the test run waits for Director.

## Variants, neighbours and controls
Net Sharpe at 0.05% / 0.10% / 0.15% per side, each plus 1 tick. Total = cumulative net return over dev.

| Run | Sharpe 0.05% | Sharpe 0.10% | Sharpe 0.15% | Total 0.05% | Total 0.10% | LB95 day | Quarters + |
|---|---|---|---|---|---|---|---|
| **A1 (primary)** 12m sign, monthly | 0.348 | 0.237 | 0.127 | +21.95% | +14.08% | -2.4e-5 | 30/60 |
| A2 3m sign | 0.086 | -0.058 | -0.201 | +4.05% | -4.55% | -6.5e-5 | 27/60 |
| A3 avg 1/3/12m signs | 0.097 | -0.037 | -0.171 | +4.05% | -2.62% | -5.1e-5 | 25/60 |
| A4 12m sign, weekly | 0.397 | 0.256 | 0.117 | +25.54% | +15.38% | -1.4e-5 | 30/60 |
| A5 vol-scaled signal | 0.371 | 0.275 | 0.180 | +19.40% | +13.84% | -1.6e-5 | 33/60 |
| A6 A1 + 10% vol overlay | 0.335 | 0.216 | 0.097 | +60.23% | +31.00% | -6.4e-5 | 30/60 |
| Neighbour lb 9 | 0.196 | 0.068 | -0.060 | +10.27% | +2.77% | -4.9e-5 | 30/60 |
| Neighbour lb 15 | 0.365 | 0.255 | 0.145 | +21.93% | +14.49% | -2.3e-5 | 34/60 |
| Neighbour vol 40 | 0.332 | 0.213 | 0.095 | +21.21% | +12.65% | -2.7e-5 | 32/60 |
| Neighbour vol 90 | 0.474 | 0.365 | 0.257 | +31.61% | +23.27% | -0.6e-5 | 29/60 |
| Control: long-only equal-risk | 0.557 | 0.480 | 0.402 | +47.02% | +39.09% | +1.6e-5 | 37/60 |
| Control: 60/40 SPY/IEF | 0.646 | 0.644 | 0.643 | +119.61% | +119.18% | +1.2e-5 | 41/60 |
| Control: random sign (1,000 draws) | median -0.401; 95th pct **0.036** | | | | | | |

A1 at 0.05% + 1 tick (0.348) is above the random-sign 95th percentile (0.036), the Amendment 2 bar. A2-A6 are reported only, not promoted.

## Amendment 1: ±1-day calendar roll shifts (A1)
| Run | Sharpe 0.05% | Sharpe 0.10% | Mean daily excess 0.10% | Total 0.10% |
|---|---|---|---|---|
| Primary (detected rolls) | 0.348 | 0.237 | +3.77e-5 | +14.08% |
| Shift -1 day | 0.291 | 0.182 | +2.92e-5 | +10.37% |
| Shift +1 day | 0.414 | 0.302 | +4.74e-5 | +18.29% |

No flip in either shifted run: Amendment 1 PASS on dev.

## Mechanical fixes
- The first launch command used `/usr/bin/time`, which is not installed, so the study never started and produced no output. Relaunched `python3 study.py --run dev` unchanged. This is the only study execution that produced results.
- No code changes. study.py ran as committed.
- Reporting extraction (not a rerun of the study): the run output stores only the random-sign median and 95th percentile, so the seeded control draws were regenerated with the same code path and seed to get A1's percentile. The regenerated median and 95th percentile match the official output exactly.
- pytest is not installed; the synthetic tests were run with `python3 -m unittest` (24/24 OK).

Raw output: results/raw/ (gitignored).
