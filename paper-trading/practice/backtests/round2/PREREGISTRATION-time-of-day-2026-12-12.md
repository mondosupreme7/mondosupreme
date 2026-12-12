# Pre-registration: time-of-day effects, SPY / QQQ / IWM plus the day-trade core list (paper only, informational, not advice)
Written Dec 12, 2026 (ET), **before any variant was run on either window**. Only these 6 variants (V1-V6) are tested. No ORB or VWAP setups are used anywhere. No order, account or write tool is used.

## Universe
- **U1 (ETF stream):** SPY, QQQ, IWM.
- **U2 (primary, pass-bar stream):** U1 plus the 60-name `CORE` list in `stocks/day-trade/engine/scripts/premarket_plan.py` (61 symbols; QQQ and IWM are in both). One trade per symbol per session per variant; no cap on simultaneous trades. Symbols are skipped on a session when any required price, ATR or SMA is missing.
- Survivorship caveat, stated up front: `CORE` was picked recently, so it favors names that did well. That flatters long variants (V1, V3 long side, V5, V6). To guard against it, a variant PASSES only if the **ETF stream U1 also has mean R > 0** at 0.05% (an extra check that can only make passing harder). U1 is otherwise reported, not used to choose.

## Fixed definitions (all times America/New_York, 1-minute bars labelled by their start minute)
- **Session open O** = open of the first bar at 9:30 or later, within 2 minutes (else skip). **Price at T** = open of the bar starting at T (the first bar at or after T, within 2 minutes, else skip the trade). **Session close** = close of the last bar of the session; it must start no earlier than 2 minutes before 16:00 (12:59 on early-close days 2024-07-03, 2024-11-29, 2024-12-24, 2025-07-03, 2025-11-28, 2025-12-24, 2026-11-27), else skip.
- **ATR14** = mean of the true range (max of H-L, |H-prior C|, |L-prior C|) over the 14 sessions ending the **prior** session, from daily bars; **atr% = ATR14 / prior close** (scale-free, so the daily-bar adjustment basis does not matter).
- **1R** = 0.5 x atr% x entry price (the unit of risk). **Intraday trades** have a hard stop 1R from entry, checked on every 1-minute bar after the entry bar (long: low <= stop, short: high >= stop); a gap through the stop fills at that bar's open. No profit target, no breakeven move. **Overnight trades (V3, V6) have no stop** (the market is closed), so a loss can exceed 1R; R is only the unit of measure.
- **Costs**: slippage of 0.05% per side applied to entry and exit prices against the trade (as `sim.py`); stress 0.10% per side. R = signed (exit - entry) / (1R in price). Stop exits take the stop price (or the gap open) minus the same slippage.
- **Move**, used by V1/V2/V4/V5: close of the last bar before the window ends divided by O, minus 1. A zero move or a missing bar means no trade.

## Variants
| ID | Rule (centre values) | Entry | Exit |
|---|---|---|---|
| V1 | If the 9:30-10:00 move is > 0, go long | price at 10:00 | session close, or the 1R stop |
| V2 | Fade the 9:30-10:00 move (up: short, down: long) | price at 10:00 | session close, or the 1R stop |
| V3 | Sign of (close of the bar starting 14:59, i.e. price at 15:00) / O - 1 sets direction (positive: long, negative: short); skipped on early-close sessions | session close | next session's open (price at 9:30), no stop |
| V4 | If \|move 9:30-11:30\| > 1.0 x atr%, fade it (up: short, down: long) | price at 11:30 | price at 13:30, or the 1R stop |
| V5 | V1, only if the prior day's close > its 200-day SMA (200 daily closes through the prior session) | price at 10:00 | session close, or the 1R stop |
| V6 | V3, only if the session's IEX volume (sum of 1-minute volume, 9:30-close) is above the mean of the prior 20 sessions' IEX volume | session close | next open, no stop |

## +/-1-step neighbors (stability and walk-forward grid only; not tuning)
- V1, V2, V5: opening window 15 / **30** / 45 minutes (entry 9:45 / 10:00 / 10:15; move measured over that window).
- V3: anchor time 14:30 / **15:00** / 15:30 (direction from the price at that time vs O).
- V4: threshold 0.75 / **1.0** / 1.25 x atr% (window 9:30-11:30 and the 11:30-13:30 hold stay fixed).
- V6: volume lookback 10 / **20** / 40 sessions (the V3 anchor stays 15:00).
- The 0.5 ATR stop, the 2-minute tolerance and the costs are not varied.

## Data (decided before running)
- **Intraday: Alpaca IEX 1-minute regular-session bars** (`adjustment=all`, so overnight returns are total-return; the stated Robinhood minute history only starts about Oct 28, 2026), cached locally. IEX prints only: the IEX "open" and "close" are the first and last IEX trades, not the NYSE/Nasdaq opening and closing auctions. V3/V6 overnight returns (last IEX print to first IEX print) therefore differ from a real market-on-close to market-on-open trade by auction and spread effects, and thin names may have a stale or late print; the 2-minute tolerance skips the worst cases but not all.
- **Daily bars (ATR14, SMA200): Robinhood `get_equity_historicals` interval `day`, `adjustment_type split`, read-only.** Probe (SPY, Jun 2023-Nov 2026): real bars with real volume from Jun 2023 (no `interpolated` filler), replies capped at about 113 bars, so about 9 calls per symbol. To keep usage small, **Robinhood daily is used for SPY, QQQ and IWM (U1)**; the other 58 names use **Alpaca daily, adjustment=split** (1 call per symbol). Both feed only scale-free ratios (atr%, close vs SMA). SPY is cross-checked between the two daily sources and the difference reported.
- Volume for V6 uses IEX 1-minute volume on both sides of the comparison (same source, same hours), not a daily source.
- Early-close sessions: V3 and V6 are skipped (the 15:00 anchor is after the close); all other variants run with the 12:59 close.

## Windows, test-once rule, costs
- Dev: 2024-06-03 to 2025-06-30. Test: 2025-07-01 to 2026-11-30, **run once**; the run script writes a marker and refuses a second test run. No parameter is chosen from dev or test: the centre values above are fixed, and the neighbors are only checked.
- Costs 0.05% per side (primary) and 0.10% (stress).

## Pass bar (test window, U2, each variant)
1. n >= 150 trades. 2. Mean R >= +0.20 at 0.05%. 3. Day-clustered bootstrap 95% CI lower bound > 0 (10,000 resamples over all sessions incl. zero-trade days, seed 20261213). 4. Mean R > 0 at 0.10%. 5. Positive in more than half of the calendar quarters. 6. Walk-forward (`passbar2.walk_forward`): the variant's neighbor grid, rolling 6-month train / 3-month OOS over Jun 2024-Nov 2026, selection from prior data only; pooled OOS mean R >= +0.10, CI low > 0, most segments positive. 7. Neighbor stability (`passbar2` rule): centre mean R > 0 and each +/-1-step neighbor has >= 50 trades, mean R > 0 and >= 50% of the centre's. 8. The ETF stream U1 has mean R > 0 at 0.05% (survivorship guard above).
- Six variants, two universes and two costs: the multiple-testing caveat applies. Trades on the same day across symbols are correlated, which the day-clustered CI accounts for. A low trade count is a valid finding (V4 is the likely one).
- Reported, never used to choose: U1 alone, by quarter, long vs short, and the dev window.

## Code
The run and analysis scripts are committed in a second commit, with their sha256, before the dev run. Any change after that is listed as a dated amendment in the report.

## Amendment 1 (Dec 12, 2026, before any variant was run)
- **Daily-bar source narrowed:** the Robinhood daily replies are cut by the connector (about 55 bars per reply when several calls run in parallel), so a full 3.3-year history took 18 calls for SPY alone. To keep usage small, **Robinhood daily bars are used for SPY only** (860 sessions, Jul 3, 2023 to Dec 3, 2026, complete; cross-checked against Alpaca daily); **QQQ, IWM and the 58 other names use Alpaca SIP daily, adjustment=split.** Only scale-free ratios use the daily bars, as stated above.
- The minute-bar cache is being built by `tod_fetch.py`; a timestamp-unit bug in its first version was fixed and the cache rebuilt before any variant ran. Fetching runs with 3 threads and the simulation with at most 3 worker processes because the machine is shared.
- No variant definition, parameter, window, cost or pass-bar item changed.

## Frozen code (sha256, committed before the dev run)
- `tod_fetch.py` 5a98104809a3ac514a3c3713bbf389014d2a90776b97c0bd7833e5d58baad8a0
- `tod_sim.py` 8361195a1235e911d78da63c150a8b6618cdcf3aae9995ff33d938196811d2cb
- `tod_analyze.py` 0626c482e1c476672efe578d104e80191457072764ed17aaa7352b446e49076e
- `rh_cache.py` d2519ae13455b04a618b9dcb1b9ee4107e704483d1974f241f0fc15845355477

## Amendment 2 (Dec 12, 2026, before any variant result existed)
- **Data:** Alpaca's data API was unreachable from the box (and in maintenance 2-8 PM ET on Dec 12), so the 61 symbols' IEX 1-minute bars (adjustment=all, regular session, Apr 1, 2024 to Dec 2, 2026) were fetched by the GitHub Actions workflow `tod-fetch.yml` (`tod_fetch_actions.py`, same session filter as `tod_fetch.py`) and downloaded as a 3-day artifact. For the 16 symbols already cached on the box the artifact was identical (same timestamps and closes). No data is committed.
- **Code:** `tod_sim.py` `load_min` re-read the compressed arrays once per day (6.7 GB peak for one symbol, OOM-killed). It now reads each array once. Output is unchanged (AAPL dev: 5,464 rows before and after). New sha256: `tod_sim.py` c633daf2258feef6a569dce17153333d870a37b82402aefb3b6ebe5fb166ef09. Other frozen hashes unchanged.
- No variant definition, parameter, window, cost or pass-bar item changed.
