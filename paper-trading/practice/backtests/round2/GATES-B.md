# Day-trade gates, Study B (blackout, day_stop): both variants FAIL (insufficient trades)

Dec 12, 2026 (ET). Paper only, informational, not advice. Pre-registration: `PREREGISTRATION-gates-b-2026-12-12.md`, committed before any Study B run. Dev results were committed (`summary_gates_b_dev.json`) before the test window ran, once. Full numbers: `summary_gates_b.json`. Harness, data, costs, windows and pass bar are identical to Study A (`GATES-A.md`, a separate PR): Alpaca IEX 1-minute bars, coverage >= 85%, live exits, 0.05% per side, stressed 0.10%. The baseline reproduced the earlier studies exactly (dev 433 trades -0.059R; test 640 trades +0.039R).

## Test window (Jul 2025 to Nov 2026, 357 sessions), unlocked cohort at 0.05% per side
| Variant | Cohort trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Whole book n / mean R | Total R vs baseline [95% CI] | Verdict |
|---|---|---|---|---|---|---|---|---|
| V1 blackout removed | 10 | +0.278 | -0.435 | +0.204 | 3/6 | 645 / +0.041 | +1.11 [-10.47, 11.48] | FAIL (n < 150) |
| V2 day_stop removed | 11 | -0.064 | -0.967 | -0.552 | 3/6 | 651 / +0.038 | -0.70 [-10.17, 9.08] | FAIL (n < 150) |

Dev (locked before test): blackout cohort 7 trades, -0.067R; day_stop cohort 5 trades, -0.269R. Both fail walk-forward and neighbor stability.

## Reading
Both gates block almost nothing: 10 trades in 17 months for the blackout windows (9:58-10:02 and the FOMC minutes) and 11 for the -4% day stop. The +0.278R on 10 blackout trades has a CI of [-0.435, +1.097]; it is noise, not evidence, and the dev window shows -0.067R on 7. There is nothing to loosen or tighten here either way; the cost of these gates, if any, is a handful of R over the whole period. The blackout and day-stop gates stay as they are.

## Data sources
Alpaca IEX 1-minute regular-session bars (cached day files; universe, ADV, gap, Rule 201 and SPY 20-day from Alpaca SIP daily), IEX coverage >= 85%. Robinhood (read-only) not used: minute history starts about Oct 28, 2026. Sizing is the v1.1 harness's (2% risk on a fixed $1,000 base per day); the live book's newer sizing policy is not modelled.
