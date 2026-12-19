# Results: SPY turn of the month (TOM): FAIL at the dev screen

Paper only, simulated money, read-only data, not advice. Run Sat 2026-12-19 ET.
Pre-registration: Stock Trader's brief `paper-trading/prereg-turn-of-month-2026-12-18.md` (written 2026-12-18 ~11 PM ET, before any strategy return was computed).
No tuning and no variants beyond the 5 pre-declared (P0-P4). No live rule, gate or workflow changed.

## Verdict
- **FAIL at the dev screen.** P0 on the post-publication development window (exits 2006-01-01 to 2015-12-31), at the brief's verdict cost floor of 0.10%/side: **n = 120, mean net -0.031% per window = -0.013R**, bootstrap-by-month 95% CI [-0.173R, +0.149R].
- Stop reasons (any one stops the study):
  1. Net mean -0.013R is at or below the +0.05R screen floor.
  2. The net mean is within its 95% CI of 0 (brief section 1 stop rule).
  3. P0 does not beat the random 4-session window control (p = 0.432; brief section 1 stop rule).
- **The test window (2016+) was not loaded or evaluated.** The Yahoo download was capped at 2016-01-01 and every series is cut at 2015-12-31 on load. Even if the screen had passed, 2016+ has only 132 windows, below the 150-trade bar, so the outcome would have been FAIL for insufficient sample.
- For context only (in-sample for the published papers): pre-2005 exits, n = 154, gross +0.452% per window, net +0.252% (+0.115R) at 0.10%/side, CI [-0.048R, +0.272R]. The effect was visible before 2006 and is gone after it, which fits post-publication decay.

## Sources (recorded)
| Item | Source |
|---|---|
| SPY, QQQ, IWM prices 1993-2015 | Yahoo Finance v8 chart API daily, `adjclose` (split- and dividend-adjusted); adjusted closes stand in for MOC fills. Downloaded with `period2=2016-01-01` |
| Prices 2016+ | Alpaca SIP daily: **not used**, because the study stopped at the dev screen |
| T-bills (secondary portfolio only) | Yahoo Finance `^IRX` (13-week T-bill yield). FRED DTB3 was unreachable from this box. T-bills do not affect per-window trade returns |

## Method
- P0: buy SPY at the close (MOC) of day -2 (second-to-last trading day of the month), sell at the close of day +3 (third trading day of the next month). A window is assigned to the period of its exit date.
- Costs: net = (1 + gross) x (1 - c) / (1 + c) - 1, with c = 0.05% or 0.10% per side. The verdict uses 0.10%/side (0.20% round trip).
- R: 1R = SD of all rolling 4-session SPY returns on the dev window = 2.333% (brief's post-2005 value: 2.207%; 1993-2015: 2.189%). R units below use 2.333%.
- CI: percentile bootstrap resampling months (windows), 10,000 draws, seed 20261218.
- Random-window control: one random 4-session SPY window per P0 window, with the entry drawn from the same calendar month as the P0 entry, same fills and costs, 1,000 draws. p = share of draws whose mean is at least P0's mean.
- Ordinary-days control: mean daily SPY return on in-window sessions (-1, +1, +2, +3) minus the mean on other sessions, bootstrap by month.

## P0 results
| Window | n | Gross mean | Net @0.05%/side | Net @0.10%/side | 95% CI @0.10% | Quarters positive @0.10% |
|---|---|---|---|---|---|---|
| **Dev, post-publication (exits 2006-2015)** | **120** | +0.169% | +0.069% (+0.030R) | **-0.031% (-0.013R)** | [-0.173R, +0.149R] | 17/40 |
| Pre-2005 (exits 1993-2005), descriptive | 154 | +0.452% | +0.352% (+0.161R) | +0.252% (+0.115R) | [-0.048R, +0.272R] | 33/52 |
| 2016+ (test) | 132 (calendar) | not evaluated | not evaluated | not evaluated | - | - |
| Jul 2025-Nov 2026 | 17 (calendar) | not evaluated | not evaluated | not evaluated | - | - |

## Controls and checks on the dev window
- Random 4-session windows, 0.10%/side: control mean -0.067% vs P0 -0.031%, **p = 0.432**. At 0.05%/side: control +0.027% vs P0 +0.069%, p = 0.406.
- Ordinary days: in-window +0.0441%/day vs out-of-window +0.0339%/day, difference +0.0102%/day, 95% CI [-0.087%, +0.103%]. Not distinguishable.
- Halves vs SPY buy-and-hold, 0.10%/side: half 1 (2005-12-29 to 2010-12-03) TOM -0.61%/yr vs SPY +1.61%/yr; half 2 (2010-12-30 to 2015-12-03) TOM -0.68%/yr vs SPY +12.69%/yr. Neither half beats buy-and-hold.
- Secondary portfolio, descriptive: TOM with T-bills in between, CAGR +0.08%, max drawdown -19.0%; SPY buy-and-hold CAGR +7.05%, max drawdown -55.2%. Exposure 18.9% of sessions.

## Variants (logged; none can pass)
| Variant | n | Gross mean | Net @0.05%/side | Net @0.10%/side | 95% CI @0.10% |
|---|---|---|---|---|---|
| P1 Santa only (descriptive, untestable) | 10 | +0.997% | +0.896% | +0.795% (+0.341R) | [-0.331R, +1.152R] |
| P2 TOM + Santa merged in December | 120 | +0.186% | +0.086% | -0.014% (-0.006R) | [-0.169R, +0.161R] |
| P3 window -1..+2 (exit day +2) | 120 | +0.130% | +0.030% | -0.070% (-0.030R) | [-0.189R, +0.127R] |
| P4 QQQ | 120 | +0.219% | +0.119% | +0.018% (+0.008R) | [-0.174R, +0.192R] |
| P4 IWM | 120 | +0.076% | -0.024% | -0.124% (-0.053R) | [-0.268R, +0.167R] |

Santa looks positive but rests on 10 dev events with a CI that spans zero, and the brief marks it untestable (33 events in all history). It is not evidence of an edge.

## Reproduce
```
python3 study.py fetch    # Yahoo v8 chart, capped at 2016-01-01; cache in $TOM_DATA (default /workspace/tom/data, git-ignored)
python3 study.py screen   # writes results/screen_results.json and results/p0_*_trades.csv
```
