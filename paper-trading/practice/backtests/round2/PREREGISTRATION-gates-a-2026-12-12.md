# Pre-registration: day-trade shadow-log gates, Study A of two (paper only, informational, not advice)
Written Dec 12, 2026 (ET), **before any gate variant was run on either window**. A 21-session March 2025 check only confirmed that the new simulator copy reproduces the old one with every gate at its live setting (16 trades, no mismatch) and that each switch runs; no gate result was read.

## Question (Director queue, item 1)
The day-trade shadow log (`stocks/day-trade/shadow.json`, `scripts/shadow_log.py`) records signals that a live gate blocked: `gap_rvol`, `risk_cap`, `max_positions`, `regime`, `or_width`, `blackout`, `day_stop`. Does any of these gates cost money, so that relaxing it would add trades worth taking? Seven gates are split into two studies of at most 6 variants each, each with the baseline: **Study A (this file): baseline + gap_rvol (RVOL half), risk_cap, max_positions, regime, or_width = 6 variants. Study B: baseline + blackout, day_stop = 3 variants** (its own file and PR; it is short because the two gates are the only ones left, and it shares this harness).

## Gate definitions (the engine's own, from `shadow_log.py` `_classify` / `_failed_gap_rvol` / `_regime_block` / `_risk_block` and `dtlib.R`)
| Gate | Live setting (v1.1 constants, unchanged in v1.3) | "Gate removed" in this study |
|---|---|---|
| `gap_rvol` | gap >= 3% **and** relative volume >= 2x | **RVOL half only:** keep gap >= 3%, drop the RVOL >= 2x filter (watchlist = top 8 by abs(gap) x min(RVOL,10) of every gap >= 3% name whose RVOL is measurable) |
| `risk_cap` | skip if stop distance > 2.5% of price (and skip if size rounds to 0 shares) | no 2.5% cap (the size-to-0-shares skip is physical and stays) |
| `max_positions` | max 3 trades per day and max 2 open | no trade-count or open-count cap (buying power 4x equity still binds) |
| `regime` | longs need SPY prior trend up and SPY above its VWAP; shorts need SPY below its VWAP, price >= $10, no Rule 201, own price below VWAP | none of these checks |
| `or_width` | ORB skipped if the opening range is > 2.5% or < 0.3% of its midpoint (VWAP setup still allowed) | ORB allowed at any width |

**Not testable with the cached data, stated before looking:** the **gap** half of `gap_rvol`. The cached sessions (`dt-backtest/data/days`) contain minute bars only for names with gap >= 3%, so names with a smaller gap have no intraday data. Fetching minute bars for every smaller-gap name is a different data build and is not done here. `gap_rvol` therefore means "RVOL filter removed" in this study, and the report says so.

## Rules, harness and data (reused, not rewritten)
- Harness: `round2/gates_sim.py`, a copy of `study1-sip/sim.py` (the port of the live entry/exit loop; constants from the engine's `dtlib.py`). With every switch off it is identical to `sim.py` (checked on 21 sessions). Switches: `min_rvol`, `max_stop_pct`, `max_trades`/`max_open`, `or_widths`, `regime_level`, `blackout_mode`, `day_loss_stop_pct` (the last two for Study B). Everything else (2% risk on a fixed $1,000 base per day, 2R target, breakeven at +1R, flatten 3:55 PM, 9:35 to 3:30 entries, fill model) is unchanged.
- **Exits use the live rules (2R target, breakeven at +1R)**, not the shadow log's "stop or session close" walk, and bars are 1-minute, not the shadow log's 5-minute. The question is what the live book would do if the gate were relaxed.
- Data: Alpaca IEX 1-minute regular-session bars cached as `dt-backtest/data/days/*.pkl` (universe, ADV, gap, Rule 201 and SPY 20-day from Alpaca SIP daily), IEX coverage >= 85% (the Study 1 / #217 primary spec). Robinhood is not used: its minute bars only start about Oct 28, 2026 (probed in #217) and cannot cover either window.
- Windows: dev Jun 1, 2024 to Jun 30, 2025; test Jul 1, 2025 to Nov 30, 2026, **run once**, after the dev results are committed. Costs 0.05% per side, stressed 0.10%. Neither window selects anything: the levels below are fixed here.

## Prior knowledge disclosed up front
Study 1 (#194/#201) and #217 ran the **baseline** on this harness and window: test 640 trades, +0.039R; this study reproduces it (check reported). No relaxed-gate variant has been run on this harness before. The live shadow log (a few December 2026 sessions) was not used to choose anything.

## Variants (6 of 6)
V0 baseline. V1 `gap_rvol` removed (RVOL). V2 `risk_cap` removed. V3 `max_positions` removed. V4 `regime` removed. V5 `or_width` removed.

## Relaxation levels (fixed now; the removal is the variant, the other levels are for walk-forward and neighbor stability only, not extra variants)
| Gate | Level 1 | Level 2 | Level 3 = variant |
|---|---|---|---|
| gap_rvol | RVOL >= 1.5x | RVOL >= 1.0x | no RVOL filter |
| risk_cap | stop cap 3.0% | stop cap 4.0% | no cap |
| max_positions | 4 trades / 3 open | 5 trades / 4 open | no cap |
| regime | drop the two SPY-vs-VWAP checks | also drop SPY prior-trend check | also drop price >= $10, Rule 201, own-VWAP (all checks) |
| or_width | 0.2% to 3.5% | 0.1% to 5.0% | any width |
The variant has one neighbor (level 2); level 1 is a second-order check. "+/-1 step" is one step toward the live setting because the variant is the endpoint.

## What is scored (primary): the unlocked cohort
A gate variant also changes which trades come later in the day (a cap frees a slot, a new name displaces another). The question is whether the gate was blocking money, so the **primary unit is the unlocked cohort: trades that appear in the variant but not in the baseline** (same date, symbol, side, setup and entry minute, at the same cost). Also reported: the whole-book mean R, the paired change in total R versus the baseline with a day-clustered 95% CI, and the count of baseline trades the variant displaced. The whole book cannot pass the bar because the baseline is +0.04R; the cohort is what a loosening would add.

## Pass bar (test window, cohort of the variant at 0.05% per side) and all required
1. n >= 150. 2. Mean >= +0.20R. 3. Day-clustered 95% CI (10,000 resamples of sessions, seed 20261212) lower bound > 0. 4. Cohort mean > 0 at 0.10% per side (cohort rebuilt from the 0.10% runs). 5. Positive in most calendar quarters (a quarter with no cohort trade counts as not positive). 6. Walk-forward (`passbar2.walk_forward`, rolling 6-month train, 3-month out of sample, grid = levels 1 to 3, over Jun 2024 to Nov 2026): pooled OOS mean >= +0.10R, CI lower bound > 0, most segments positive. 7. Neighbor stability (`passbar2.neighbor_stability`, centre level 3, on the test window): level 2 has >= 50 trades, mean > 0 and >= 50% of the centre's mean. A cohort with n < 150 is reported as FAIL (insufficient), not as a null result.
Informational label, not a pass condition: **GATE SUPPORTED** when the test cohort's mean is below 0 and its CI upper bound is below 0 (the gate is blocking losers).
A PASS would mean only "worth a Director-reviewed proposal", never a rule change. Nothing here touches the swing gates or any live threshold.

## Caveats stated in advance
- Six gates and two costs: multiple-testing caveat; a PASS would need a fresh forward check.
- Sizing is the v1.1 harness's 2% risk on a fixed $1,000 base; the live book's later sizing policy is not modelled.
- IEX 1-minute volume is a partial print of consolidated volume, so RVOL is IEX versus IEX (as in Study 1), and the coverage filter drops thin names.
- The gap half of `gap_rvol` is untested (above).
- Walk-forward uses dev and test together as the span; it is a pass condition, not a tuning step.

## Processing limits
At most 3 worker processes. Test window guarded by a marker file; it refuses a second run.

## Frozen code (sha256, committed before the dev run)
- `gates_sim.py` 5499a81eecbb7bb2f4aaafdb885fe52f5f2b200498c8f01f8032fcc2c411ede2
- `gates_run.py` a073c0fb3cb422d5f5c9e6c95eceb989a273a6c86516130c4e80d272c43bdc6a
- `gates_analyze.py` da1bf15e07c1729286db8c050aceae904f2f3e56dfb8532c1ca6c909af47c12e
Any change after the dev run is listed as a dated amendment in the report.
