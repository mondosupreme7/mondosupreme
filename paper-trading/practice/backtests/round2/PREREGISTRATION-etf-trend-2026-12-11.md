# Pre-registration: ETF 200-day trend rule (forward only)

Written Dec 11, 2026 (ET), before any forward data exists. Paper only. Not advice. No live rule changes from this file; live changes need the owner's approval through Director. Scoring code: `etf_trend.py` (same folder). Its sha256 and this file's sha256 are recorded in the PR; the scorer prints this file's sha256 on every run.

## Hypothesis
A monthly 200-day trend filter on five ETFs gives a higher Sharpe ratio and a lower maximum drawdown than buy-and-hold SPY.

## Rule (frozen)
- Universe: SPY, QQQ, IWM, TLT, GLD. No additions or removals.
- Signal: at each month-end close (the last regular session of the calendar month), for each ETF, compare the close with its 200-session simple moving average of closes, that close included. Above means hold; at or below means cash.
- Size: each held ETF targets 20% of current equity. Unheld sleeves are cash earning 0%. Gross exposure is between 0% and 100%; no leverage, no shorts.
- Execution: orders fill at the next session's open. Every month each sleeve is rebalanced back to its 20% or 0% target, with the trade sized off equity at that open. No stops, no intramonth changes.
- Start: the first fill is at the 2026-12-14 open using the 2026-11-30 month-end signal (the latest one before the start).
- Costs on every traded dollar: 0.05% per side plus half the Corwin–Schultz spread per side. The spread is the 21-pair rolling mean (at least 10 pairs) of the two-day high/low estimate, using the overnight adjustment, with negative pairs set to 0 and only data through the session before the trade.
- Data: Alpaca SIP daily bars, adjustment=all, so dividends and splits are included in both legs.

## Benchmark
100% SPY bought at the 2026-12-14 open and held to the end, paying the same entry cost (0.05% + half spread). There's no exit cost.

## Forward window
- 2026-12-14 to 2027-12-31: at least 12 months, ending at the first month-end on or after 2027-12-14.
- Only forward sessions count. No past window is evidence. A sanity backtest exists only to check that the code runs, and it is labeled NOT EVIDENCE.
- An interim look (`etf_trend.py forward --interim`) is labeled as such. It can't end the test early or change anything.

## Test (fixed before any data is seen)
- Daily close-to-close returns for both legs. The first day's return runs from the entry (1.0) to the first close.
- Sharpe = mean/sd × √252 with a 0 risk-free rate. MDD = largest peak-to-trough fall in compounded equity.
- dSharpe = Sharpe(strategy) − Sharpe(SPY). dMDD = MDD(SPY) − MDD(strategy).
- Paired circular moving-block bootstrap on the daily return pairs: block length 21 sessions (about one month, which keeps volatility clustering and monthly rebalancing together), 10,000 draws, seed 20261214. Each draw is the forward length.
- PASS only if both one-sided 95% lower bounds clear zero: the 5th percentile of dSharpe > 0 and the 5th percentile of dMDD > 0.
- Anything else is FAIL. There is no partial credit, and the threshold, block length, universe, weights, SMA length and cost model can't be retuned.

## Expected power (stated up front)
About 250 sessions is short. The drawdown half is likely to pass because the book is at most 100% invested and usually diversified. The Sharpe half is a strict test and may well fail even if the rule is reasonable. A FAIL will be reported as a FAIL.

## Not in scope
LLM or news signals, any change to swing or day-trade gates, and any live order.
