# SetupAlpha Bollinger pullback on point-in-time S&P 500: FAIL (paper only, simulated money, not advice)

Run Sat 2026-12-19 (ET). Pre-registration: `PREREG.md` (written 2026-12-18 before any return for this setup was computed).
The dev screen passed, so the test window (2016+) was run exactly once. No tuning, no extra variants.
No live rule, gate or workflow was changed.

## Verdict
**FAIL.** P0 on the test window at 0.10%/side: **528 trades, +0.194R** per trade (mean net +1.76%/trade).
That is below the +0.20R bar. Every other test check passed (details below). Only P0 could pass.

## Dev screen (signals 2005-01-01 to 2015-12-31, Yahoo v8 daily)
Screen rule: stop if P0 at 0.10%/side is <= +0.05R or has < 75 trades.

| Variant | Trades | Mean R @0.05% | Mean R @0.10% | Mean R @0.15% | Mean net %/trade @0.10% |
|---|---|---|---|---|---|
| **P0 (primary)** | 552 | +0.108 | **+0.091** | +0.074 | +0.81% |
| P1 next-open entry | 3,448 | +0.066 | +0.046 | +0.027 | +0.29% |
| P2 limit at 2.0 SD | 845 | +0.125 | +0.107 | +0.090 | +0.81% |
| P3 no SPY RSI filter | 909 | +0.098 | +0.079 | +0.059 | +0.51% |

P0: 552 trades >= 75 and +0.091R > +0.05R, so the screen passed and the test ran.

### Dev survivorship bound
Yahoo has no data for most removed members. Of 775 tickers that were S&P 500 members at any point in 2003-2015,
432 have usable dev data. **64.0% of member-days in 2005-2015 are covered** (2005: 53%, 2015: 73%).
340 tickers are missing on at least one member-day. The Alpaca SIP backfill of 143 removed members
(`/workspace/stock-trader/breadth-count/alpaca_missing/`) starts 2016-01-04, so it cannot fill pre-2016 gaps.
Bound: assume the uncovered member-days would have produced trades at the same rate as covered ones (about 312 trades),
and count each as a loser:
- at -1R each: P0 dev mean = **-0.30R**;
- at the average losing P0 trade (-0.87R): **-0.26R**.
So the dev pass is not robust to the missing delisted names. The true dev result may be well below the screen line.

## Test window (signals 2016-01-01 to 2026-11-30, Alpaca SIP daily, split-adjusted)
Alpaca SIP starts 2016-01-04, so after the 200-session warm-up the first trades are in 2016Q4.

| Variant | Trades | Mean R @0.05% | Mean R @0.10% | Mean R @0.15% | Mean net %/trade @0.10% | Day-clustered 95% CI (R @0.10%) | Quarters positive |
|---|---|---|---|---|---|---|---|
| **P0** | 528 | +0.210 | **+0.194** | +0.178 | +1.76% | [+0.103, +0.282] | 36/44 |
| P1 next-open entry | 3,256 | +0.072 | +0.054 | +0.036 | +0.43% | [+0.012, +0.095] | 27/44 |
| P2 limit at 2.0 SD | 760 | +0.143 | +0.127 | +0.111 | +1.21% | [+0.059, +0.194] | 33/44 |
| P3 no SPY RSI filter | 938 | +0.063 | +0.045 | +0.027 | +0.73% | [-0.040, +0.124] | 27/44 |

Quarters: 44 calendar quarters 2016Q1-2026Q4; 2016Q1-Q3 have no trades (warm-up) and count as not positive.

### P0 pass bar (test, 0.10%/side)
| Check | Result | |
|---|---|---|
| Sample: n >= 150 and n >= required n | 528 trades; required n 212 (SD 0.853R, day design effect 1.49); MDE 0.089R | pass |
| Mean net >= +0.20R | **+0.194R** | **FAIL** |
| Day-clustered 95% lower bound > 0 | +0.103R | pass |
| Positive at 0.10%/side | +0.194R (also +0.178R at 0.15%/side) | pass |
| Positive in most quarters | 36/44 | pass |
| Jul 2025-Nov 2026 positive on its own | 72 trades, +0.271R, +3.15%/trade | pass |
| Both halves beat SPY over the same holding window | 2016-2020: +1.47%/trade excess (202 trades); 2021-2026: +1.47%/trade (326 trades) | pass |
| Control (a) any eligible day, 1,000 random draws | random mean -0.018R (95th pct -0.006R); p = 0.001 | pass |
| Control (b) increment over plain RSI(2) (#258 spec, this universe) | RSI(2): 38,550 trades, -0.020R; P0 - RSI(2) = +0.214R, CI [+0.122, +0.304] | pass |
| Trimmed mean (5%) > 0 | +0.244R | pass |
| Walk-forward (calendar years) | positive in 9 of 11 years; negative 2016 (8 trades, -0.13R) and 2018 (65 trades, -0.13R) | pass (most) |
| Neighbor stability | declared neighbors all > 0 at 0.10%: P2 (2.0 SD) +0.127R, P1 (next open) +0.054R, P3 (no SPY filter) +0.045R. The 3.0 SD neighbor was not pre-registered and was not run | pass |
| DSR (4 logged variants) | per-trade SR 0.228, DSR 0.9996 | reported |

Post-publication slice (from 2026-11-24): 1 P0 trade, -0.10R. Too short to judge; keep logging forward.

### Secondary, portfolio level (P0, 10 slots x 10%, 0.10%/side)
| | CAGR | Max drawdown | Sharpe | |
|---|---|---|---|---|
| P0 portfolio, 2016-2026 | 8.6% | -15.2% | 0.75 | average exposure 11.7% |
| SPY buy and hold | 12.5% | -34.2% | 0.75 | |
| P0, 2016-2020 | 4.7% | -15.2% | 0.42 | SPY 13.3% |
| P0, 2021-2026 | 12.0% | -10.8% | 1.08 | SPY 12.1% |
The deep limit fills rarely (528 fills from 8,253 selected orders), so the portfolio is mostly in cash and trails SPY.

## Data sources and coverage
- Universe: point-in-time S&P 500 from fja05680/sp500 (`sp500_hist.csv`, snapshots to 2026-08-18), removed names included.
  Cross-check against Wikipedia's historical components: ticker-level comparison is noisy because of renames and
  ticker reuse (e.g. YHOO/AABA, TSO/ANDV, BHI/BHGE), so no reliable mismatch count is claimed.
- Dev (pre-2016): Yahoo Finance v8 chart API daily bars, 2004-01-02 to 2016-01-29 (bars after 2015 only close dev trades).
  OHLC scaled by adjclose/close (split- and dividend-adjusted). Sources: existing v8 caches from Stock Trader's
  dojidad-count (490 tickers) and the rubber band study (3 tickers); 283 missing tickers were requested again from the
  v8 API and all returned "No data found, symbol may be delisted". yfinance was not used.
- Dev data quality: CPWR, EP and MI have corrupt Yahoo series (>70% of bars with O=H=L=C and impossible jumps) and were
  treated as coverage gaps. SII is partly stale (about 39% flat bars) but kept.
- Test (2016+): Alpaca SIP daily bars, adjustment=split (split-only, as instructed). Sources: Stock Trader's
  double7-count split cache (631 members), the breadth-count backfill of removed members (107 more), and a direct
  Alpaca SIP split fetch for SPY and 33 members missing from those caches. FB is mapped to META (rename).
  Reused tickers with a gap > 10 sessions (ANSS, APC, BBBY, CAM, CSRA, NFX, PCL, POM, SPLS) keep only the segment
  that overlaps the ticker's index membership.
- Test coverage: **99.7% of member-days** 2016-01-04 to 2026-11-30 (2016: 98.0%). Largest gaps: STI (990 member-days),
  WYND (606), APTV (474), ANDV (397), BHGE (378), AABA (367), mostly renamed or delisted tickers.
- Adjustment note: dev uses dividend-adjusted Yahoo prices; test uses split-only Alpaca prices. Over a ~6-session hold the
  dividend difference is small (a few bp), far less than the 0.006R gap to the bar, but the two windows are not identical.
- Point-in-time: all indicators use data through the signal close only; membership is the latest snapshot on or before the signal date.

## Implementation notes
- RSI(2) is Wilder; SD20 is the sample SD (ddof=1); ATR14 is Wilder. Setup, limit, 0.1% fill rule, slot ranking by 200-day
  return, and the RSI(2) > 70 next-open exit follow `PREREG.md` section 3.
- Slots freed by an exit at the open are available for limit fills later that same day.
- A held name whose data ends (delisting or acquisition) exits at its last close. No dev P0 trade ended this way.
- R = net return / (2 x ATR14 at the signal close / entry price). Net return = exit x (1 - c) / (entry x (1 + c)) - 1.
- Control (a): PIT members with >= 200 sessions, random ranking, next-open entry, same exit and 10 slots, 1,000 draws.
- Control (b): #258 V1 rules (close > SMA200, RSI(2) < 10, next-open entry, stop 1.5 ATR, exit next open after close > SMA5,
  10-session time exit, one position per symbol) on this universe and period.
- Bootstrap: 10,000 resamples clustered by signal day, seed 20261218.

## Files
- `PREREG.md`, `study.py` (one pipeline: `assemble-dev`, `fetch-dev`, `screen`, `fetch-test`, `test`),
  `screen_dev.json`, `coverage_dev.json`, `results_test.json`, `quarters_dev.csv`, `quarters_test.csv`.
- Trade lists and the data cache stay outside the repo (`scratch/`, `data/`, git-ignored).

Decision is Director's.
