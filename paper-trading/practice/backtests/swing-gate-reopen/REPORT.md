# SPY swing-gate reopen study: report (paper only, informational, not advice)

**Result: all 6 variants FAIL on the untouched test window (signals 2025-07-01 to 2026-11-30).** Every variant, baseline included,
has only 22 closed trades (bar: >= 150), so the verdict is **FAIL (insufficient sample)**. On top of that, test expectancy is negative
(-0.34R), the clustered lower bound is below 0, and only 2 of 6 quarters are positive. No rule change is supported.
Simulated money only. No brokerage order, account or alert call. Swing gates and `scripts/swing-params.json` unchanged; every variant
only tightens the current gate.

## Timeline (ET, 2026-12-18)
- Pre-registration committed in d88f046 at 14:59, before any scan or simulation.
- Stage-1 scans (live scan functions, checkpointed) finished about 15:27 (dev), 15:34 (test) and 15:38 (long history).
- Dev evaluated, then the single test run, then long history (supporting context). The test window was evaluated once and not rerun.

## What was measured
Official swing entries from a point-in-time replay of the live functions (`analyze`, `build_flags`, `finalize_swing`, `official_picks`,
`evaluate_picks`), as in `scripts/replay-swing-scan.py`. Each variant changes only the regime reopen rule; the cautious cap of 2 picks when
SPY is under its 50-day is unchanged. Signal at the close; fills, stops, targets and the 8-day time stop follow the live evaluator.
R per trade as `_trade_r` with costs on both sides. Variants as pre-registered: V0 baseline (single close at/above the 200-day),
V1 A (reopen only on a close >= 2% above), V2 B (reopen only after two straight closes above), V3 A-or-B, V4 A at 1.5%, V5 A at 2.5%.

## Test window (2025-07-01 to 2026-11-30, 357 sessions), verdict
| Variant | trades | expR @0.05% | expR @0.10% | 95% CI (day-clustered) | quarters + | walk-forward halves | blocked vs baseline | Verdict |
|---|---|---|---|---|---|---|---|---|
| V0 baseline | 22 | -0.340 | -0.359 | [-0.682, 0.026] | 2/6 | -0.391 / -0.230 | - | **FAIL** (n < 150) |
| V1 A 2% | 22 | -0.340 | -0.359 | [-0.682, 0.026] | 2/6 | -0.391 / -0.230 | 0 | **FAIL** (n < 150) |
| V2 B 2 closes | 22 | -0.340 | -0.359 | [-0.682, 0.026] | 2/6 | -0.391 / -0.230 | 0 | **FAIL** (n < 150) |
| V3 A-or-B | 22 | -0.340 | -0.359 | [-0.682, 0.026] | 2/6 | -0.391 / -0.230 | 0 | **FAIL** (n < 150) |
| V4 A 1.5% | 22 | -0.340 | -0.359 | [-0.682, 0.026] | 2/6 | -0.391 / -0.230 | 0 | **FAIL** (n < 150) |
| V5 A 2.5% | 22 | -0.340 | -0.359 | [-0.682, 0.026] | 2/6 | -0.391 / -0.230 | 0 | **FAIL** (n < 150) |

All six rows are identical because no variant blocked a test trade. In the test window the variants differ from baseline by only
1-3 gate-open sessions out of 357 (gate-open sessions: baseline 336, A 335, B 335, A-or-B 335, 1.5% 336, 2.5% 333), and none of those
sessions (2026-04-08 to 2026-04-10) had a swing-eligible name. So the test window cannot tell the variants apart, and the incremental
effect is mostly visible in the long window below (supporting context only).
Test quarters (baseline): 2025Q3 3 trades -1.17R; 2025Q4 5 / -0.66R; 2026Q1 7 / +0.14R; 2026Q2 3 / +0.15R; 2026Q3 3 / -0.61R; 2026Q4 1 / -0.23R.

## Dev window (2024-06-03 to 2025-06-30, 269 sessions), reported, not a gate
| Variant | trades | expR @0.05% | expR @0.10% | 95% CI (day-clustered) | quarters + | blocked vs baseline |
|---|---|---|---|---|---|---|
| V0 baseline | 22 | +0.367 | +0.337 | [-0.020, 0.852] | 5/5 | - |
| V1 A 2% | 22 | +0.367 | +0.337 | [-0.020, 0.852] | 5/5 | 0 |
| V2 B 2 closes | 22 | +0.367 | +0.337 | [-0.020, 0.852] | 5/5 | 0 |
| V3 A-or-B | 22 | +0.367 | +0.337 | [-0.020, 0.852] | 5/5 | 0 |
| V4 A 1.5% | 22 | +0.367 | +0.337 | [-0.020, 0.852] | 5/5 | 0 |
| V5 A 2.5% | 22 | +0.367 | +0.337 | [-0.020, 0.852] | 5/5 | 0 |
Dev gate-open sessions: baseline 227, A 224, B 225, A-or-B 225, 1.5% 225, 2.5% 222. The 5 sessions where variants differ
(2025-03-24, 03-25, 05-12 to 05-14) had no swing-eligible name. Dev walk-forward halves: +0.706R (11) / +0.027R (11).
Dev was positive but turned negative in test; with 22 trades in each window neither is distinguishable from noise.

## Long history (signals 2017-01-03 to 2024-05-31, 1,865 sessions): SUPPORTING CONTEXT ONLY, not part of the bar
| Variant | trades | expR @0.05% | expR @0.10% | 95% CI (day-clustered) | quarters + | gate-open sessions | blocked trades vs baseline (mean R, total R) | diff expR vs baseline |
|---|---|---|---|---|---|---|---|---|
| V0 baseline | 122 | -0.074 | -0.100 | [-0.250, 0.102] | 13/30 | 1482 | - | - |
| V1 A 2% | 117 | -0.071 | -0.097 | [-0.248, 0.105] | 12/30 | 1427 | 5 (-0.140, -0.70) | +0.003 |
| V2 B 2 closes | 115 | -0.062 | -0.089 | [-0.244, 0.116] | 12/30 | 1455 | 7 (-0.259, -1.82) | +0.011 |
| V3 A-or-B | 117 | -0.071 | -0.097 | [-0.248, 0.105] | 12/30 | 1457 | 5 (-0.140, -0.70) | +0.003 |
| V4 A 1.5% | 117 | -0.071 | -0.097 | [-0.248, 0.105] | 12/30 | 1443 | 5 (-0.140, -0.70) | +0.003 |
| V5 A 2.5% | 117 | -0.071 | -0.097 | [-0.248, 0.105] | 12/30 | 1413 | 5 (-0.140, -0.70) | +0.003 |

Blocked baseline trades:
- A variants (2%, 1.5%, 2.5%) and A-or-B blocked the same 5: QCOM 2018-10-16 (-0.00R), TDG 2020-03-02 (-1.01R), FBIN 2020-03-02 (-1.01R),
  ITT 2023-03-16 (+0.60R), MUFG 2023-03-16 (+0.72R). 2 winners, 3 losers.
- B (2 closes) blocked those 5 plus SF 2018-03-26 (-0.11R) and WTRG 2020-03-04 (-1.01R): 7 trades, 2 winners.
- No variant added a trade.
The tighter reopens removed a few losing trades, mostly the March 2020 entries, and lifted long-history expectancy by only +0.003R to +0.011R.
Every variant stays negative (about -0.06R to -0.07R), with the clustered lower bound below 0 and fewer than half the quarters positive.
The long window itself has 122 baseline trades, still under 150.

## Verdict against the pre-registered bar (test)
| Check | V0 | V1 A | V2 B | V3 A-or-B | V4 1.5% | V5 2.5% |
|---|---|---|---|---|---|---|
| n >= 150 | no (22) | no (22) | no (22) | no (22) | no (22) | no (22) |
| expR >= +0.20R | no | no | no | no | no | no |
| CI low > 0 | no | no | no | no | no | no |
| expR > 0 at 0.10% | no | no | no | no | no | no |
| positive in most quarters | no (2/6) | no | no | no | no | no |
| walk-forward | no | no | no | no | no | no |
| neighbor stability | - | no | no | - | - | - |

## Data sources
- Prices/volume for all symbols and SPY, 2016-01-04 to 2026-12-17: Alpaca **SIP** daily bars, split-adjusted (not dividend-adjusted).
  Robinhood daily bars are real only from about mid-2023 and replies are capped near 20 KB, so the universe history and warm-up used the
  harness's Alpaca source. SIP volume is consolidated; the live scan uses Yahoo volume for its dollar-volume gates.
- Robinhood (read-only): SPY close cross-check on 791 overlapping sessions from 2023-06-01 (median abs diff 0.000%, max 0.605%);
  sectors from fundamentals; earnings report dates from the earnings calendar (7-day earnings gate) for all three windows.
- Universe: current swing universe (5,090 names) plus 632 inactive listed common/ordinary/ADR names. ETFs excluded.

## Caveats
- Trade counts are far below 150 in dev and test. Official swing entries are rare: 49 (dev) and 38 (test) official picks, 22 closed trades each.
- Stage 1 scanned only names meeting necessary conditions for eligibility (liquidity, >= 5% above a rising 200-day, 21-day pullback limit,
  up close, volume reversal). Checked against the full scan on 2024-12-20, 2024-11-05 and 2018-10-16: no eligible name was missed.
- Sectors are today's Robinhood classification (sector cap 1). 10 delisted or unmatched names got a sector by hand from the company name.
- Earnings dates come from Robinhood's calendar, which may not list every small reporter; the live scan uses the Nasdaq calendar.
- The replay ignores positions already open, as `replay-swing-scan.py` does. Signals after about 2026-11-20 may not have a full
  fill/hold window before the data ends on 2026-12-17; unresolved picks are not counted as trades.
- The B neighbor (3 closes) was not pre-registered because of the 6-variant cap.

## Files
PREREGISTRATION.md, scan_candidates.py, evaluate.py, series.py, fetch_daily.py, summary_{dev,test,long}.json,
trades_{dev,test,long}.csv, sessions_{dev,test,long}.csv (per-session gate state per variant and eligible count).
