# Data fixes: before/after swing replay (Dec 11, 2026, ET)

Paper only. Measurement only. No gate, entry rule, sizing, stop or target changes.

## What changed
- `scripts/alpaca_data.py` now requests stock bars with `adjustment=split` instead of `adjustment=all`. Yahoo chart `quote.close` (`scripts/update-oversold-stocks.py:1932-1939`) is split-adjusted but not dividend-adjusted, so both sources now share one basis.
- A batch that is still rate limited (429) after its retries is re-read one symbol at a time, with the same backoff. Only symbols that still fail are skipped and logged. Before, the 429 stopped every later batch.
- `stocks/day-trade/engine/scripts/dtlib.py` archives the 1-minute bars each run read. This is for reproduction only and the engine never reads it back.

## Replay setup
- Window: **250 sessions, 2025-12-05 to 2026-12-03**, the same for before and after, with the same code.
- Before = live merge (`alpaca_data.combine_daily`) of Yahoo quote bars with Alpaca IEX daily bars at `adjustment=all`. After = the same merge with `adjustment=split`. Both run `replay-swing-scan.py` `replay_sessions`, which uses the live gate functions.
- Earnings: the Nasdaq calendar plus Yahoo chart events, the same in both runs. Sectors are unknown in both runs.
- Speed: the earlier runs were slow, not stalled. The earnings calendar took about 20 minutes over the network, and each 250-session pass took about 25–50 minutes of single-core CPU in `analyze`. `fast_replay.py` caches the merged bars and the earnings data once and runs the independent sessions in 6 parallel processes. It matched the serial script exactly on a 3-session check (funnel, picks, trades, mixed counts), and its before result matches the earlier serial 250-session before result (48 / 28 / −0.1097).

## Swing replay, 250 sessions to 2026-12-03
| | Before (adjustment=all) | After (adjustment=split) |
|---|---:|---:|
| Symbols priced | 5,044 | 5,044 |
| Official picks | 48 | 51 |
| Filled, closed trades with R | 28 | 32 |
| Fill rate | 0.583 | 0.628 |
| Mean R (bootstrap 95% CI) | −0.110 (−0.534, +0.323) | −0.138 (−0.523, +0.275) |

### Official picks that changed: 9 (3 dropped, 6 added)
| Change | Symbol | Picked on | Outcome after |
|---|---|---|---|
| dropped | AMGN | 2026-09-18 | never filled / not closed |
| dropped | KRG | 2026-08-13 | never filled / not closed |
| dropped | UNP | 2026-09-22 | never filled / not closed |
| added | CSX | 2026-09-22 | never filled / not closed |
| added | E | 2026-06-29 | filled, time stop, +1.66R |
| added | FDX | 2026-06-11 | never filled / not closed |
| added | RHI | 2026-09-18 | filled, stopped out, −1.00R |
| added | SBCF | 2025-12-31 | filled, stopped out, −1.00R |
| added | TTE | 2026-06-16 | filled, stopped out, −0.999R |

### Trades that changed
- **Added:** 4 filled trades, E 2026-06-29, RHI 2026-09-18, SBCF 2025-12-31 and TTE 2026-06-16. **Dropped:** none.
- **Same trade, slightly different R:** 16 trades that appear in both runs have the same outcome but an R that differs by at most 0.010, because split-adjusted prices move entries, stops and exits slightly. For example, LOGI 2025-12-19 goes from −0.9989 to −0.9996, and PAG 2026-10-08 from +2.7681 to +2.7643.

Reading: the split-only basis changes 9 of about 50 official picks and adds 4 filled trades, 3 of them losers. Mean R moves from −0.110 to −0.138, and both CIs span zero. The fix is about data consistency, not performance, and these samples are far too small to judge performance.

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
