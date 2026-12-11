# Pre-registration: strategy survey, top 3 (Dec 11, 2026, ET)

Paper/simulated only. Not advice. No live rule, swing gate or scorecard changes. Written **before** any result of these three rules was computed on any window.

## Data and windows (fixed up front)
- Yahoo Finance daily bars via `yfinance` 1.8.0, `auto_adjust=True` (OHLC adjusted for splits and dividends together, so total return), downloaded once with **end = 2024-01-01**. Nothing from 2024 onward is read, so the spent Jul 2025–Nov 2026 window (and the Jun 2024–Jun 2025 dev window) is never touched. File: `yahoo_daily.pkl`.
- Universe: liquid ETFs only (no single stocks, so no survivorship issue): SPY, QQQ, IWM, DIA, EFA, AGG, SHY.
- **Develop window: data start – 2010-12-31.** Used only to check that the code runs (warm-up and walk-forward training). No parameter is chosen from it: every centre parameter below is the published default.
- **Holdout: 2011-01-01 – 2023-12-31 (13 years), scored once.** All pass/fail conditions are measured here.
- Each strategy is run once on the holdout with one script run (`survey.py`). No re-runs with changed rules.

## Costs
- 0.05% per side on traded notional, always against the trade (primary). Stress: 0.10% per side.
- Spread proxy: Corwin–Schultz (2012) two-day high/low estimate, 21-session rolling mean through the prior day (`r2lib.rolling_spread` logic), half of it added per side on top of 0.05%. Reported as a third cost line; it is known to be biased upward for very tight ETFs, so it is reported, not required.

## R convention (trade strategies S2, S3)
Neither published rule uses a stop. To express results in R without changing the rule, **notional risk = 2.5 × ATR(14)** (Wilder) at the signal close, as a fraction of the entry fill. R = net trade return / (2.5 × ATR14 / entry). No actual stop is placed.

## S1 — Global Equities Momentum (dual momentum, Antonacci 2014/2017) — allocation strategy
- At each month's last trading close: compute L-month total return (close-to-close, L×21 sessions) of SPY, EFA and SHY (T-bill proxy).
- If SPY return > SHY return (absolute momentum): hold the better of SPY and EFA (relative momentum). Otherwise hold AGG.
- 100% of the book in the chosen ETF; switch at the **next session's open**; no trade if unchanged. Fractional shares.
- Centre L = 12. Grid L ∈ {6, 9, 12, 15}; neighbours are 9 and 15.
- Benchmark: SPY buy-and-hold over the same holdout days (bought at the first holdout open, same cost model).
- "Trades" = monthly holding periods (also report the number of switches).

## S2 — Connors RSI(2) pullback on index ETFs (Connors & Alvarez 2008; Lehmann 1990 short-term reversal)
- Universe SPY, QQQ, IWM, DIA, each run independently (max one open position per ETF, 25% of book each for the equity curve).
- Entry signal at close t: close > SMA(T) and RSI(2) (Wilder, alpha 1/2) < X. Buy at the open of t+1.
- Exit signal at close: close > SMA(E). Sell at the next open. Time cap: sell at the open after 10 sessions held.
- Centre (X, E, T) = (10, 5, 200). Grid X ∈ {5, 10, 15}, E ∈ {3, 5, 7}, T ∈ {150, 200, 250}.

## S3 — Turn-of-the-month (Ariel 1987; Lakonishok & Smidt 1988; McConnell & Xu 2008)
- Universe SPY, QQQ, IWM, DIA, each run independently (25% of book each).
- Let day 0 be the last trading day of the month and +k the k-th trading day of the next month. Buy at the **close** of day −a (market-on-close; the calendar is known in advance) and sell at the close of day +b.
- Centre (a, b) = (1, 3), i.e. hold days 0..+3 (the Lakonishok–Smidt −1..+3 window in their indexing). Grid a ∈ {0, 1, 2}, b ∈ {2, 3, 4}.

## Pass bar (all required, on the holdout)
Trade strategies (S2, S3):
1. n ≥ 150 trades (else labelled "unproven" and FAIL).
2. expR ≥ +0.20R at 0.05% per side.
3. Day-clustered bootstrap 95% CI low > 0 (10,000 reps, seed 20261211).
4. expR > 0 at 0.10% per side.
5. Positive expR in more than half of the 13 holdout years.
6. Walk-forward: rolling refit, 36-month train / 12-month test, step 12 months, starting from data start; selection = best train expR with ≥ 30 train trades over the full grid. Only test segments inside the holdout count (13). Pass = pooled OOS expR ≥ +0.10R, its day-clustered CI low > 0, and more than half of segments with expR > 0.
7. Neighbour stability at ±1 grid step on each axis around the published centre, on the holdout: every neighbour ≥ 50 trades, expR > 0 and ≥ 50% of centre expR.

Allocation strategy (S1):
1. ≥ 150 monthly holding periods (13 years = 156).
2. Paired circular block bootstrap of daily returns vs SPY buy-and-hold (block 21, 10,000 reps, seed 20261214, same as `round2/etf_trend.py`): 5th percentile of ΔSharpe > 0 **and** 5th percentile of ΔMDD (SPY MDD − strategy MDD) > 0.
3. Block-bootstrap 95% CI low of mean daily return > 0.
4. At 0.10% per side, observed Sharpe still above SPY's and MDD still below.
5. Strategy return positive in more than half of the 13 years.
6. Walk-forward: same 36/12/12 rolling scheme; selection = best train Sharpe over L grid; pass = pooled OOS Sharpe > SPY Sharpe over the same days and more than half of segments with positive return.
7. Neighbours L = 9 and 15 on the holdout: each has Sharpe > SPY Sharpe and MDD < SPY MDD.

## Reported for every strategy (descriptive)
Sharpe (annualised, daily equity), max drawdown, mean R or mean return with CI, profit factor, trade count, cost-stressed lines, walk-forward segments, neighbour table, and a regime table: entry day tagged by prior-close SPY vs its 200-day SMA and by SPY 20-day realised volatility tercile (cuts from the holdout), mean R (or mean daily return) with day-clustered CI per bucket. Descriptive only.

## Not tested here (and why)
Cross-sectional stock momentum and pairs/stat-arb need a point-in-time stock universe and shorting; overnight-only holding pays two sides every day (0.10%/day at our cost model, larger than the documented ~0.03%/day overnight premium); stand-alone volatility targeting without leverage is mostly a risk overlay and failed out of sample for the market factor (Cederburg et al. 2020). The 5-ETF 200-day trend rule is already pre-registered forward-only and is not re-run.
