# PREREG — ST-41: PR #389 day-trade guardrails vs the pre-merge baseline (paper only, simulated money)

Written 2026-12-24 (ET), before any strategy result was computed. Only data-availability probes were run first
(SIP/IEX 1-minute bar counts on sample days; EDGAR cache date ranges). No trades, returns or indicators were computed.

## Commits under test
- BASELINE = 1b6ec30, the first parent of 7debba0 (main before #389 was merged).
- V1 = 7debba0, "Add paper-trading risk guardrails and a JSON decision log. (#389)", the merged head.
  The PR head named in the brief, 7717661, has the same study-relevant files; any difference is recorded in RESULTS.md.

## Baseline rule (read from 1b6ec30)
- Watchlist: gap >= 3% at the open, RVOL >= 2x (max of premarket and first-5-minute RVOL vs the prior 9 sessions),
  prev close >= $5, 3-month ADV >= $50M, no leveraged/inverse ETFs, top 8 by |gap| x min(RVOL, 10).
- Entries 9:35 to 15:30 ET (early close 12:30). ORB until 11:00 (OR width 0.30-2.50%, fresh break of OR high+0.01 / low-0.01,
  stop at the other side of the OR). VWAP reclaim long / VWAP rejection short from 10:30.
- Longs need SPY prior close > SPY 20-day SMA and SPY above VWAP. Shorts need SPY below VWAP, price >= $10, no Rule 201,
  and the name below its own VWAP. Data-release blackouts 9:58-10:02 (plus the extra windows listed in dtlib).
- Stop distance <= 2.50% of price. Target 2R. Stop to breakeven at +1R. Flatten 15:55 (12:55 early close).
- Sizing = the ledger's current forward policy: risk 0.5% of equity, cash only (buyingPowerMultiple 1),
  notional capped at available cash. Max 3 trades/day, max 2 open, one entry per symbol per day, -4% realized daily halt,
  10% drawdown-from-peak block. entriesPaused is true on the live book; the backtest ignores the pause flag only, because
  the question is how the rules behave if entries were on. Every other gate is kept.
- Fills: entry at max(trigger, bar open) for longs (mirror for shorts) with slippage; stops fill at min(open, stop)
  (gap-through filled at the gap open); targets at max(open, target); flatten at the bar open/close.

## Variants (6 total including baseline; no others will be added)
- B0 baseline (1b6ec30).
- V1 full PR bundle as merged: (a) trend agreement, (b) missing-indicator block, (c) earnings block, (d) no same-session
  re-entry / no averaging down, (e) -2% start-of-day marked-equity entry halt, (f) 1xATR gap-through-stop shrink,
  (g) 1% risk cap, 25% notional cap, max 2 open (plus the PR's intraday stale/missing data checks).
- V2 (a) only: no trade when (close > 20-day SMA) differs from (last weekly close > 10-week SMA), computed on the name's own daily bars.
- V3 (f)+(g) only: sizing caps.
- V4 (c) only: earnings block.
- V5 (e) only: -2% marked-equity halt.
(b) and (d) are not separate variants: (d) duplicates baseline rules (one entry per symbol per day via tradedSymbols,
no adds to an open position), and (b) only binds when daily history is short. Both are counted inside V1 and reported.

## Data
- Primary feed: Alpaca SIP. Daily SIP bars (adjustment=all) for all active+inactive US symbols, 2015-06 to 2026-11, for
  the universe, gaps, ADV, Rule 201, SPY trend and the daily indicators. SIP 5-minute premarket/OR bars for RVOL.
  SIP regular-session 1-minute bars for every watchlist candidate and SPY.
- IEX sensitivity: IEX 1-minute bars exist only from about 2020-10 (probe), so IEX cannot cover dev 2016-2020.
  IEX is run on the test window only, as a sensitivity check, with the same SIP-built watchlist.
- Daily indicators use only completed bars dated before the session (prior-day close). 
- Earnings: EDGAR 8-K Item 2.02 filing dates from the submissions cache
  /workspace/net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub (mapped ticker->CIK as in
  /workspace/swing-costcheck-1224/analyze.py), supplemented by /workspace/stock-trader/practice/candidate-screen-2026-12-24/earn_events_8k.json.
  Coverage (share of trades whose symbol maps to a CIK with 8-K 2.02 history) is reported. ETFs have no earnings.
  Earnings timing (before open vs after close) is taken from the acceptance time: accepted before 09:30 ET = that day's
  session is the reaction session; otherwise the next session. The block applies the PR's rule as coded:
  earnings date in [session, session + 2 calendar days], hold_sessions=1.

## Windows
- Dev: 2016-01-04 to 2020-12-31. Test (run once, only if dev passes): 2021-01-04 to 2026-11-30, and it must also be
  positive on 2025-07-01 to 2026-11-30 alone.
- Note: HOLDOUT.md in backtests/ says 2024+ is spent for day-trade variants and approval needs the forward holdout.
  This study follows the brief's windows and reports that caveat.

## Costs
0.05% per side (engine slippage), stressed at 0.10% and 0.15% per side. Expectancy is in R, where R is the planned
per-share risk (entry - planned stop).

## Metrics
For each variant: trades, expectancy R at each cost, day-clustered bootstrap 95% CI (2000 resamples, seed 389),
positive quarters / total quarters, and the owner's list: total return, CAGR, max drawdown, win rate, average win vs
average loss, profit factor, trade count, average hold time, SPY buy-and-hold over the same period.
Equity compounds from $1,000 across sessions.

## Risk audits
- Stops gapped through: count and extra loss vs the stop price (fills at the gap open, already in the engine).
- Trades held through earnings (entry session to exit session overlaps an earnings reaction), should be 0 under V1.
- Worst losing streak (consecutive losing trades) and its peak-to-trough equity loss.

## Partial-bar leak check
The merged intraday_step.py fetches D.chart(s, "1d", "6mo") and passes the bars straight to indicators_from_bars with no
drop of today's bar. Yahoo/Alpaca daily charts include today's in-progress bar during the session. Measure, on dev
baseline signals, how often the trend-agreement decision and the ATR-based shrink differ when today's partial daily bar
(built from the session's 1-minute bars up to the signal minute) is appended, versus completed prior-day bars only.
This is diagnostic and not a variant.

## Pass bar (per variant, dev first)
All of: >= 150 trades; expectancy >= +0.2R at 0.05%; day-clustered 95% lower bound > 0; expectancy > 0 at 0.10%;
positive in most calendar quarters; AND beats the baseline (higher expectancy R at 0.05% than B0, and total return
not lower than B0). The baseline's own pass/fail on the same bar (minus the beats-baseline clause) is reported.
Dev decides: a variant goes to the single test run only if it passes on dev. If no variant passes on dev, stop and
report the dev FAIL; the test window is not run.

## Kill condition
Stop without a test run if: no variant passes the dev bar; or dev SIP data cannot be built for the baseline watchlist;
or the baseline produces < 150 dev trades (underpowered). Study closes 2026-12-31 at the latest.
