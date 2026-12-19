# VWAP-rejection shorts: breakeven stop at +1R vs keeping the original stop. FAIL at the dev screen (paper only, simulated money, not advice)

Run Sat 2026-12-19 (ET). Pre-registration: `PREREG.md`, committed before any result was computed (branch commit 0dc8d4b).
Pipeline: `study.py screen`, then `study.py controls dev`. `study.py test` refuses to run because the dev screen failed, so the test window (Jul 2025-Nov 2026) was **not touched** by this study.
No live rule, gate or workflow changed. Swing gates unchanged.

## Hypothesis and choice
Queue rank 1 in `paper-trading/practice/hypotheses.md` (Stock Trader, 2026-12-15), the only untested entry: on VWAP-rejection shorts, moving the stop to breakeven at +1R lowers expectancy versus keeping the original stop until 2R or the 15:55 ET flatten. No new un-backtested swing-entry rule from Stock Trader this week (his briefs are all studied or parked), so the queue entry went first.

## Variants (6 pre-registered; only P1 could pass)
P0 baseline (breakeven at +1R, current rules); **P1 no breakeven on VWAP-rejection shorts (primary)**; P2 breakeven at +0.5R; P3 breakeven at +1.5R; P4 breakeven at +1R only on a completed 1-minute close; P5 no breakeven on any setup.
P0 reproduces the unmodified engine `study1-sip/sim.py` trade for trade (asserted in code), and matches PR #217: IEX cov>=85% dev, 59 VWAP-rejection shorts, -0.397R at 0.05%/side.

## Verdict
**FAIL. Stopped at the post-publication dev screen.** P1 on dev (IEX, coverage >= 85%, VWAP-rejection shorts): **59 trades** (below the 75 floor) and **-0.669R at 0.10%/side** (at or below +0.05R). Both stop conditions are met.

On the queue's directional question: on dev, removing the breakeven made these shorts **worse**, not better. Paired P1 - P0 on the same 59 entries at 0.10%/side: **-0.055R**, day-clustered 95% CI [-0.188, +0.096], with 12 trades changed. The CI includes 0, so the difference is not established, but the sign is opposite to the hypothesis.

## Dev results, VWAP-rejection shorts (Jun 2024-Jun 2025, 269 sessions)
Trades are counted at 0.10%/side; the count shifts by a trade or two across cost levels because costs change sizing and skip checks.

| Spec | Variant | Trades | Mean R @0.05% | Mean R @0.10% | Mean R @0.15% | Day-clustered 95% CI @0.10% |
|---|---|---:|---:|---:|---:|---|
| IEX cov>=85% (primary) | P0 baseline | 61 | -0.397 | -0.582 | -0.711 | [-0.850, -0.278] |
| | **P1 no breakeven** | **59** | **-0.490** | **-0.669** | **-0.781** | **[-0.954, -0.344]** |
| | P2 BE +0.5R | 62 | -0.277 | -0.496 | -0.594 | [-0.751, -0.215] |
| | P3 BE +1.5R | 60 | -0.493 | -0.672 | -0.753 | [-0.949, -0.360] |
| | P4 BE +1R on close | 61 | -0.414 | -0.582 | -0.711 | [-0.850, -0.278] |
| | P5 no BE, all setups | 57 | -0.535 | -0.704 | -0.769 | [-0.985, -0.388] |
| SIP cov>=85% | P0 | 104 | +0.149 | +0.048 | -0.078 | [-0.231, +0.314] |
| | P1 | 102 | +0.063 | -0.023 | -0.152 | [-0.312, +0.255] |
| | P2 | 105 | -0.028 | -0.060 | -0.168 | [-0.280, +0.152] |
| | P3 | 103 | +0.091 | -0.006 | -0.169 | [-0.282, +0.267] |
| | P4 | 103 | +0.145 | +0.020 | -0.102 | [-0.257, +0.299] |
| | P5 | 99 | +0.122 | +0.012 | -0.119 | [-0.278, +0.285] |
| IEX cov 0 | P0 | 63 | -0.226 | -0.322 | -0.455 | [-0.623, -0.011] |
| | P1 | 63 | -0.258 | -0.412 | -0.538 | [-0.719, -0.089] |

Paired P1 - P0 at 0.10%/side: SIP -0.055R, CI [-0.153, +0.043] (102 pairs); IEX cov 0 -0.041R, CI [-0.165, +0.101] (62 pairs). Every spec points the same way: keeping the original stop did not help on dev.
Book level (all setups), IEX cov>=85%, 0.10%/side: P0 421 trades -0.156R; P1 418 trades -0.164R.
P1 exits, IEX primary, 0.10%: stop 45, target 2R 8, flatten 6. P0: stop 39, breakeven stop 12, target 2R 7, flatten 3.

P1 by quarter, IEX primary, 0.10%/side (trades / mean R): 2024Q2 1 / +2.268; 2024Q3 7 / -0.724; 2024Q4 14 / -0.677; 2025Q1 18 / -0.867; 2025Q2 19 / -0.610. **1 of 5 quarters positive.**

## Controls (dev, P1)
| Spec | Cost/side | Random-entry control mean R (95% of draws) | P1 mean R | p (control >= P1) | SPY shorted over same minutes, mean R |
|---|---|---|---:|---:|---:|
| IEX cov>=85% | 0.05% | -0.145 [-0.447, +0.161] | -0.490 | 0.986 | -0.117 |
| IEX cov>=85% | 0.10% | -0.296 [-0.588, +0.011] | -0.669 | 0.994 | -0.091 |
| IEX cov>=85% | 0.15% | -0.427 [-0.690, -0.156] | -0.781 | 0.998 | -0.100 |
| SIP cov>=85% | 0.10% | -0.269 [-0.505, -0.041] | -0.023 | 0.019 | -0.026 |
| IEX cov 0 | 0.10% | -0.245 [-0.572, +0.071] | -0.412 | 0.847 | -0.030 |

On the primary spec P1 is worse than random short entries on the same names and sessions, and worse than shorting SPY over the same minutes. On SIP, P1 beats the random control (p = 0.019) but is about equal to shorting SPY (-0.023R vs -0.026R) and is negative at 0.10%.
SPY buy-and-hold over dev: +19.0% (prior close 512.22 before 2024-06-03 to close 609.52 on 2025-06-30).

## Coverage and loser bound (dev)
| Spec | Candidate name-days | With coverage >= 85% | Share | Missing imputed at -1R | P1 loser bound @0.10% |
|---|---:|---:|---:|---:|---:|
| IEX cov>=85% | 8,393 | 3,267 | 38.9% | 92.6 trades | -0.871R |
| SIP cov>=85% | 10,224 | 9,554 | 93.5% | 7.2 trades | -0.087R |
| IEX cov 0 | 8,393 | 3,267 | 38.9% | 98.8 trades | -0.771R |
The IEX gap is thin IEX minute coverage of candidate names, not missing or delisted symbols; the universe is each day's gap candidates among names trading that day. No pre-2016 Yahoo data was used, so the pre-2016 loser-bound screen rule does not apply. Either way the bound is negative.

## Not run
Test window Jul 2025-Nov 2026 (also the required Jul25-Nov26 check), walk-forward and neighbour stability on test: not run, because the study stopped at the dev screen. For reference only, PR #217 reported the baseline-exit VWAP-rejection shorts on that window at -0.019R over 120 trades (IEX) and -0.135R over 160 (SIP).

## Data sources
- Robinhood, read-only `get_equity_historicals`: probed before any result. SPY 1-minute bars on 2025-03-03 were interpolated filler (105 of 106 bars), so Robinhood was not used for any result.
- Primary: Alpaca IEX 1-minute bars, harness cache `/workspace/dt-backtest/data/days`, coverage >= 85%.
- Sensitivities: Alpaca SIP 1-minute bars (`days_sip`, coverage >= 85%) and IEX with no coverage filter.
- Watchlist inputs: Alpaca SIP daily bars as built by the harness.

## Files
`PREREG.md`, `study.py`, `screen_dev.json` (all variants, specs, coverage, paired differences, quarters), `results_dev.csv`, `controls_dev.json`. Per-trade dumps are in `results/` (git-ignored).
