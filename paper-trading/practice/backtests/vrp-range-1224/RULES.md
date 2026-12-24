# RULES: VRP_range SPY/BIL timing, dev screen 1990-2015 (frozen BEFORE any strategy return was computed)
Written 2026-12-24, about 18:30 ET. Simulated paper-trading research only. Dev window 1990-01-31..2015-12-31 only.
Every price file is cut at 2015-12-31 on load. No 2016+ price or return is loaded or computed.
Before this file was frozen, only these ran: the MDE (calendar counts only, mde.json) and the duplicate check
(signal correlations only, duplicate_check.json). No strategy or benchmark return had been computed.

## Gate results already recorded
- MDE (annualized IR, 2.8/sqrt(years)): dev 1990-2015 (26.0 y) = 0.55, which is not above 0.8, so the screen continues.
  For reference, a 2016-01..2026-11 test (10.92 y, 43 non-overlapping 3-month holds, about 44 effective overlapping holds) = 0.85.
- Duplicate check: VRP_range vs VIX/VIX3M (2006-07..2015-12, n=114): Pearson -0.14, Spearman -0.31.
  VRP_range vs inverse 63-day realized vol: Pearson -0.40, Spearman -0.56. No absolute correlation is above 0.7, so it is not a duplicate.
  (VRP_range vs inverse VIX level: Spearman -0.76. This is reported for information only; inverse VIX is not one of the named failed rules.)

## Data
- Yahoo v8 chart API daily bars (not yfinance): ^VIX close, ^GSPC high/low/close, SPY adjclose (total return), BIL adjclose, ^IRX close.
- Parkinson range uses ^GSPC high/low for the whole window, because SPY starts 1993-01-29. On 1993-2015 the daily SPY and ^GSPC high/low ratios have a median ratio of 1.0005.
- Equity total return: SPY adjclose from 1993-01-29. Before that, ^GSPC price return plus a dividend accrual of 1.92%/yr
  (the 1993-2015 mean annualized SPY-TR minus ^GSPC price return), spread evenly over trading days.
- Cash: ^IRX before BIL exists. Daily cash return = (^IRX close of the prior trading day / 100) / 252, with ^IRX forward-filled.
  BIL adjclose return from 2007-05-31.

## Signal (month-end close t)
- RV_range,t = sum over the last 21 trading days up to t of (100*ln(H/L))^2 / (4*ln 2).
- RV_cc,t = sum over the same 21 days of (100*ln(C/C_prev))^2.
- VRP_range,t = VIX_t^2 / 12 - RV_range,t. VRP_cc,t = VIX_t^2 / 12 - RV_cc,t.
- Thresholds are point-in-time: the percentile rank of the current value among all month-end values from 1990-01 through t (expanding).
  Trading starts at the 36th month-end (1992-12-31), so every threshold uses at least 36 observations.
  Median: rank >= 0.5 means hold SPY. Top tercile: rank >= 2/3 means hold SPY. Otherwise hold cash.

## Holding and execution
- A decision at month-end close t takes effect at that close and is held to the month-end close 3 months later.
- Overlapping tranches: 3 tranches, each 1/3 of capital. Each month one tranche is reset by the new decision. The other two keep their holdings.
- Non-overlapping: one decision every 3 months, at quarter-end month-ends (Mar/Jun/Sep/Dec), with 100% of capital.
- Costs: c per side on traded notional. A switch between SPY and cash trades both legs, so it costs 2c of the switched amount.
  Initial entry costs one side. Costs c = 0.05%, stressed at 0.10%.
- Within a tranche, holdings drift with returns between decisions. A tranche that keeps the same asset is not traded, except for drift, which is ignored.

## Arms (6; A1 is primary)
- A1 (primary): VRP_range, expanding median, overlapping tranches.
- A2: VRP_range, expanding median, non-overlapping quarterly.
- A3: VRP_range, expanding top tercile, overlapping tranches.
- A4: VRP_range, expanding top tercile, non-overlapping quarterly.
- A5: sensitivity, VRP_cc, expanding median, overlapping tranches.
- A6: sensitivity, VRP_cc, expanding top tercile, overlapping tranches.
Every arm is a trial. No arm may rescue another. The verdict is on A1. A2-A6 are reported alongside it.

## Benchmarks
- SPY buy-and-hold (total return), with one entry cost.
- Equal-exposure mix: a constant SPY weight w equal to the arm's average daily SPY weight over the dev window, with the rest in cash.
  It is rebalanced monthly at month-end and pays the same costs on its rebalancing trades.

## Trade definition and metrics
- Trade = one decision's 3-month hold (a tranche for overlapping arms, the whole book for non-overlapping arms).
- Trade return = asset return over the 3-month hold, net of the costs of entering and exiting that hold's position.
- Excess per trade = trade net return minus the equal-exposure mix net return over the same dates.
- Portfolio metrics on the daily equity curve: total return, CAGR, max drawdown, and SPY buy-and-hold over the same dates.
- Trade metrics: trade count, win rate (trade net return > 0), average win vs average loss, profit factor, average hold in trading days.
- Worst losing streak: the longest run of consecutive losing trades, plus the worst peak-to-trough of cumulative trade excess.
- Month-clustered LB95 of mean excess per trade: trades are clustered by decision month. With overlapping holds the monthly excess series is
  serially dependent, so the SE uses Newey-West with 3 lags on the monthly mean excess. LB95 = mean - 1.96*SE.
- 5-year subperiods by decision date: 1993-1997, 1998-2002, 2003-2007, 2008-2012, 2013-2015 (the first decision is 1992-12-31 and counts in 1993-1997).

## Dev pass bar (A1, all must hold)
1. Mean excess per trade over the equal-exposure mix >= 0.40% at 0.05%/side.
2. Month-clustered LB95 of that excess > 0.
3. Mean excess per trade > 0 at 0.10%/side.
4. Mean excess per trade > 0 in most (at least 3 of 5) 5-year subperiods.
Also reported: excess vs SPY buy-and-hold, and the trade count.
A dev pass only qualifies the idea for a separate pre-registered 2016+ test. It is not a live rule.

## Stop
The screen ends when all 6 arms have results and A1 has a verdict.
