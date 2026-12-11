# Data fixes: before/after swing replay (Dec 11, 2026, ET)

Paper only. Measurement only. No gate, entry rule, sizing, stop or target changes.

## What changed
- `scripts/alpaca_data.py` now requests stock bars with `adjustment=split` instead of `adjustment=all`. Yahoo chart `quote.close` (`scripts/update-oversold-stocks.py:1932-1939`) is split-adjusted but not dividend-adjusted, so both sources now share one basis.
- A batch that is still rate limited (429) after its retries is re-read one symbol at a time, with the same backoff. Only symbols that still fail are skipped and logged. Before, the 429 stopped every later batch.
- `stocks/day-trade/engine/scripts/dtlib.py` archives the 1-minute bars each run read. This is for reproduction only and the engine never reads it back.

## Replay setup
- Script: `/workspace/datafix-work/datafix_replay.py` (not committed). It builds the live merge with `alpaca_data.combine_daily`, using Yahoo quote bars plus Alpaca IEX daily bars, then runs `replay-swing-scan.py` `replay_sessions`, which uses the live gate functions.
- Earnings: the Nasdaq calendar plus Yahoo chart events, the same in both runs. Sectors are unknown in both runs.
- **Before** = Alpaca `adjustment=all`. **After** = Alpaca `adjustment=split`.
- The planned window was 250 sessions to 2026-12-03. The "before" run finished on that window. The 250-session run was stopped at about 2:50 AM ET, before "after" finished, and was restarted on **120 sessions to 2026-12-03**.

## Swing replay, 250 sessions to 2026-12-03 (before only)
| | Before (adjustment=all) | After (adjustment=split) |
|---|---:|---:|
| Symbols priced | 5,044 | pending |
| Official picks | 48 | pending |
| Filled | 28 | pending |
| Closed trades with R | 28 | pending |
| Mean R (bootstrap 95% CI) | −0.110 (−0.534, +0.323) | pending |

**After numbers are pending.**

## Swing replay, 120 sessions to 2026-12-03 (re-run)
| | Before (adjustment=all) | After (adjustment=split) |
|---|---:|---:|
| Symbols priced | 5,044 | not run |
| Official picks | 28 | not run |
| Filled | 18 | not run |
| Closed trades with R | 18 | not run |
| Mean R (bootstrap 95% CI) | −0.179 (−0.716, +0.386) | not run |

**Open blocker:** the "after" run on 120 sessions had not finished by the 3:45 AM ET cutoff, so it was stopped. Whether the split-only change moves swing picks, fills or mean R is still unmeasured. The price-basis table above is the only before/after evidence so far.

## Price basis, full 2-year series (today's universe, 5,044 symbols with Yahoo bars)
| | adjustment=all (before) | adjustment=split (after) |
|---|---:|---:|
| Sessions where the series keeps the Yahoo close (Alpaca IEX had no bar) | 21,179 | 21,179 (same sessions) |
| Alpaca sessions whose close differs from the Yahoo close by more than 0.1% | 75.5% | 51.5% |
| Same, more than 1% | 42.9% | 17.4% |
| Median absolute gap, Alpaca close vs Yahoo close | 0.659% | 0.107% |

The split-only change cuts the basis gap but does not remove it. What remains is mostly IEX-versus-consolidated closing-print differences, plus some split and corporate-action mismatches. Those remaining >1% sessions (17.4%) need a separate look.

## Day-trade overlay check (Alpaca OHLC plus Yahoo volume)
- `overlay_trade_bars` matches bars by minute, or by New York session for daily bars, never by price. So alignment does not depend on the adjustment. Covered by `test_minute_overlay_lines_up_by_minute_after_split_only_change`.
- 1-minute bars, last 5 sessions, SPY QQQ AAPL XOM KO JPM T: the `all` and `split` results are identical. 1,785–1,947 Yahoo minutes match per symbol, and Yahoo volume is kept. Median difference vs Yahoo is 0.004–0.02%, which is IEX vs consolidated noise.
- Daily bars, 1 year: sessions where the Alpaca close is more than 0.1% off the Yahoo close fall sharply with split. SPY goes from 194 to 3 of 251, KO from 243 to 9, and VZ from 210 to 10. The premarket daily context (SPY prior close vs its 20-day SMA) therefore lines up better with Yahoo.

## Other places that depend on dividend-adjusted prices
- `trade_bars` (day-trade engine) uses the same `_stock_query`, so it also moves to split. That matches Yahoo, as shown above.
- Crypto bars carry no adjustment parameter.
- No gate, ledger or settlement code reads a dividend-adjusted series directly. Backtests under `paper-trading/practice/backtests/` use their own SIP `adjustment=all` downloads and are unchanged.
