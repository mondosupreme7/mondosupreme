# Pre-registration: RSI(2) ETF pullback swing entry (paper only, simulated money, informational, not advice)

Written 2026-12-18 (ET), before any price data for this study was downloaded (dev or test) and before any trade was simulated.
No brokerage order, account or alert call. No live rule, gate, routine or workflow changes. The swing gates are not touched.

## Hypothesis (reading list idea #1, `paper-trading/study-reading-2026-12-18.md`)
Buying short-term pullbacks (RSI(2) < 10) in ETFs that are above their 200-day SMA, and exiting on a bounce above the 5-day SMA,
earns at least +0.2R per trade after costs, and beats entering on any eligible day.

## Universe (fixed)
SPY, QQQ, XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU (the 10 named in the reading-list write-up).

## Rules (common to all variants)
- Indicators on daily bars, computed per symbol on that source's adjusted prices:
  - SMA(n): simple mean of the last n closes, including the current close.
  - RSI(2): Wilder RSI, period 2 (first average = simple mean of the first 2 changes; then Wilder smoothing).
  - ATR(14): Wilder ATR (true range uses the prior close; first ATR = simple mean of the first 14 true ranges; then Wilder smoothing).
- Signal at the close of day t. Eligible: close_t > SMA200_t. RSI variants also need RSI(2)_t < threshold.
- Entry: buy at the open of day t+1 (no signal-close fills). If the symbol already holds an open position at that open, the signal is ignored.
  A position that exits at an open frees the symbol for a new entry at that same open.
- 1R = 1.5 x ATR(14) at the signal close. Protective stop = entry - 1R.
- Stop handling, on every session the position is held, starting with the entry session:
  - entry session: if low <= stop, exit at the stop;
  - later sessions: if the open <= stop, exit at the open (gap); else if low <= stop, exit at the stop.
  - If a scheduled open exit and a gap through the stop coincide, the fill is the open (same price).
- Signal exit: if close_d > SMA5_d on a session d >= entry session, sell at the open of d+1.
- Time exit: with cap N, sell at the open of the session N trading days after the entry session (entry session = day 1 of the hold,
  so the exit is at the open of entry session + N). N = 10 for the base rule. Whichever exit comes first applies.
- Trades still open at the end of the downloaded data are closed at the last available close and counted; their number is reported.
- Window assignment: a trade belongs to the window of its signal day t. Dev trades may exit in 2016; for that, Yahoo bars through
  2016-01-29 are used only to close dev trades (no dev signal after 2015-12-31). Test trades signalled up to 2026-11-30 may exit
  after that date; Alpaca bars through 2026-12-18 are used only to close them.
- No portfolio cap across symbols: each symbol trades independently, one position per symbol.

## Variants (6, fixed)
| id | entry filter (plus close > SMA200) | time-exit cap N |
|---|---|---|
| V1 (exact rule) | RSI(2) < 10 | 10 |
| C10 | control: any eligible day | 10 |
| V2 | RSI(2) < 5 | 10 |
| V3 | RSI(2) < 15 | 10 |
| V4 | RSI(2) < 10 | 5 |
| C5 | control: any eligible day | 5 |

## Data sources (fixed)
- Dev: signals 2005-01-01 to 2015-12-31. Yahoo Finance adjusted daily bars (split- and dividend-adjusted; yfinance, auto_adjust=True),
  downloaded from 2003-01-01 for indicator warm-up.
- Test: signals 2016-01-01 to 2026-11-30. Alpaca SIP daily bars (feed=sip, adjustment=all), downloaded from 2015-01-01 for warm-up.
  Run exactly once. No tuning on the test window.
- Data checks (reported, not gates): missing sessions per symbol; overlap comparison of Yahoo vs Alpaca SIP adjusted closes on
  2015 (dev warm-up year) only.

## Costs
0.05% per side (primary), 0.10% per side (stress). Net R = [exit x (1 - c) - entry x (1 + c)] / (entry - stop).

## Statistics
- Expectancy = mean net R per trade.
- 95% CI: bootstrap clustered by signal day (all trades from the same signal day resampled together), 10,000 resamples, seed 20261218.
- Quarters: calendar quarters of the signal day; test window spans 2016Q1..2026Q4 (44 quarters). A quarter with no trades is not
  positive. "Most" = more than half of the 44 quarters (> 22).
- Recent slice: signals 2025-07-01 to 2026-11-30, expectancy at 0.05%.
- Versus control: variant expectancy at 0.05% minus the expectancy of the control with the same cap (C10 for V1, V2, V3; C5 for V4).
  Also reported: day-clustered 95% CI of the difference (information only).
- Neighbor stability (+/-1 step), using the registered neighbors:
  - V1: V2, V3, V4 all have test expectancy > 0 at 0.05%.
  - V2, V3, V4: V1 has test expectancy > 0 at 0.05%.
  - Controls are benchmarks, not candidates.

## Pass bar (test window, unchanged from the brief)
A candidate variant PASSES only if all hold:
1. at least 150 trades;
2. expectancy >= +0.20R at 0.05% per side;
3. day-clustered 95% lower bound > 0;
4. expectancy > 0 at 0.10% per side;
5. positive in most calendar quarters;
6. neighbor stability as defined above;
7. recent slice (Jul 2025 - Nov 2026) expectancy > 0 at 0.05%;
8. beats its control's expectancy at 0.05%.
Dev results are reported, not a gate. Failures are reported as FAIL with the checks that failed.
