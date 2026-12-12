# Day-trade gates, Study A: all five variants FAIL

Dec 12, 2026 (ET). Paper only, informational, not advice. Pre-registration: `PREREGISTRATION-gates-a-2026-12-12.md`, committed before any run. Dev results were committed (`summary_gates_a_dev.json`) before the test window ran, once. Full numbers: `summary_gates_a.json`.

## Setup in one paragraph
Engine v1.1 constants (unchanged in v1.3) via `gates_sim.py`, a copy of the Study 1 / #217 simulator whose defaults reproduce it. Alpaca IEX 1-minute bars, coverage >= 85%, live exits (2R target, breakeven at +1R), 0.05% per side, stressed 0.10%. Each variant removes one gate; the **unlocked cohort** (trades the variant has and the baseline does not) is scored against the pass bar. The baseline reproduced the earlier studies exactly: dev 433 trades (-0.059R), test 640 trades (+0.039R, CI [-0.060, 0.143], -0.043R at 0.10%).

## Test window (Jul 2025 to Nov 2026, 357 sessions), cohort at 0.05% per side
| Variant | Cohort trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Baseline trades displaced | Whole book n / mean R | Total R vs baseline [95% CI] | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| V1 gap_rvol (RVOL filter removed) | 38 | -0.168 | -0.522 | -0.358 | 1/6 | 15 | 663 / 0.03 | -5.27 [-22.02, 11.49] | FAIL |
| V2 risk_cap (2.5% stop cap removed) | 44 | -0.03 | -0.375 | -0.02 | 2/6 | 28 | 656 / 0.049 | +6.88 [-11.58, 25.98] | FAIL |
| V3 max_positions (3 trades / 2 open removed) | 145 | -0.105 | -0.301 | -0.226 | 1/6 | 15 | 770 / -0.003 | -27.69 [-60.16, 3.35] | FAIL |
| V4 regime (all SPY/short checks removed) | 646 | -0.03 | -0.127 | -0.078 | 3/6 | 309 | 977 / 0.002 | -22.91 [-98.71, 53.09] | FAIL |
| V5 or_width (0.3-2.5% removed) | 2 | 0.419 | -1.162 | 0.361 | 1/6 | 1 | 641 / 0.043 | +2.3 [0.0, 6.6] | FAIL |

None reaches n >= 150 with +0.20R, a CI above 0, a positive 0.10% result, or passing walk-forward and neighbor stability. V3 (the position caps) is the only one with a cohort near the trade count (145) and it loses -0.105R (-0.226R at 0.10%); the whole book is worse by -27.7R in total (CI [-60.2, +3.4]). **V4 (regime)**: the biggest cohort (646 trades), -0.030R, CI [-0.127, +0.066]: statistically a zero, not an edge, and it adds 646 trades (the book goes from 640 to 977, 309 baseline trades displaced) and the whole book ends at +0.002R. None meets the informational "gate supported" label (cohort CI upper bound below 0), so the data neither shows the gates are blocking winners nor that they are blocking losers; they are blocking noise.

## Dev window (locked before test)
| Variant | Cohort trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Baseline trades displaced | Whole book n / mean R | Total R vs baseline [95% CI] | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| V1 gap_rvol (RVOL filter removed) | 23 | -0.063 | -0.542 | -0.143 | 2/5 | 12 | 444 / -0.06 | -1.08 [-12.99, 11.38] | - |
| V2 risk_cap (2.5% stop cap removed) | 43 | -0.0 | -0.292 | -0.035 | 2/5 | 28 | 448 / -0.065 | -3.44 [-21.67, 13.64] | - |
| V3 max_positions (3 trades / 2 open removed) | 77 | -0.053 | -0.33 | -0.084 | 1/5 | 4 | 506 / -0.059 | -3.9 [-24.66, 17.95] | - |
| V4 regime (all SPY/short checks removed) | 393 | 0.032 | -0.084 | -0.013 | 4/5 | 191 | 635 / 0.03 | +44.94 [-7.82, 98.32] | - |
| V5 or_width (0.3-2.5% removed) | 0 | - | - | - | - | 0 | 433 / -0.059 | +0.0 [0.0, 0.0] | - |

## Why V5 (or_width) is empty: the gates mask each other
An ORB's stop is the other side of the opening range, so any range wider than 2.5% already fails `risk_cap` (stop > 2.5% of price). Removing `or_width` alone therefore changes almost nothing (0 cohort trades on dev, 2 on test); removing `risk_cap` alone leaves the wide-range ORBs blocked by `or_width`. The joint removal of both gates, which is the real test of "wide opening ranges", was not pre-registered and was not run (a seventh and eighth variant would break the six-variant limit and it would be tuned on what we saw). Offer for a Study A2 if Director wants it.

## Walk-forward and neighbors
All five fail walk-forward and neighbor stability (see JSON). Partially relaxed levels are also negative on test (e.g. regime L1 -0.037R, L2 -0.041R; max_positions L1 -0.097R, L2 -0.094R).

## What this study could not test
- The **gap** half of `gap_rvol`: the cache holds minute bars only for gap >= 3% names, so smaller-gap names have no intraday data. V1 is the RVOL half only. A full test needs a new data build (minute bars for gap 1 to 3% names).
- The sizing here is the v1.1 harness's (2% risk on a fixed $1,000 base per day); the live book's newer sizing policy is not modelled, and exits are the live 2R/breakeven rules, not the shadow log's no-cap walk on 5-minute bars.

## Data sources
Alpaca IEX 1-minute regular-session bars (cached day files built earlier; universe, ADV, gap, Rule 201 and SPY 20-day from Alpaca SIP daily), IEX coverage >= 85%. Robinhood (read-only) was not used: its minute history starts about Oct 28, 2026 (probed in #217), so it covers none of the dev window and about 23 test sessions.

## Conclusion
No gate in Study A should be loosened on this evidence. Nothing changes in the live book; the swing gates are untouched.
