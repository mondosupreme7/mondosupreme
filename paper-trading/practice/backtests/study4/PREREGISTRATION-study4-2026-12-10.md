# Pre-registration: Study 4 — daily mean-reversion, ETF trend, momentum, event-drift and intraday tail (paper only, simulated money, informational, not advice)

Written 2026-12-10 (ET), **before** any run on the test window (2025-07-01 to 2026-11-30). Nothing here changes live rules; swing gates are untouched. No orders are placed.

Goal: find any long-only setup with expectancy >= +0.10R per trade after costs (the bottleneck for the $1,000 -> $1M paper challenge). Study 1 (ORB/VWAP, +0.039R baseline), Study 2 (opening-gap fade/continuation, SPY 200d split) and the overnight hold all failed.

## Disclosed dev-only look (before pre-registering)
All of this used the **dev window 2024-06-03..2025-06-30 only**. The test window's returns were not examined for any of these.
1. Descriptive/sanity runs (full engine, with stops and costs) of the 5 daily variants below at *default* literature parameters, both cost levels: V1 +0.055R (n=397), V2 +0.032R (n=240), V3 -0.100R (n=50), V4 +0.019R (n=118), V5 -0.109R (n=151) at 0.05%/side.
2. A one-at-a-time parameter look, 27 configs (stop multiple, holding cap, RSI threshold, volume ratio, gap size, breakout/exit lengths), then 5 more V3 configs because V3 produced too few trades (n=50). Every config is in `dev_grid_log.txt`. Result: V1 stayed +0.01..+0.065R in all 6 configs; V2 +0.01..+0.05R; V4 -0.27..+0.02R; V5 -0.18..+0.06R; V3 ranged -0.03..+0.75R but only with n=28..160 and with one setting (55/20, 10 positions) at +0.26R n=85. I **kept the default parameters for V1, V2, V4, V5** (differences between configs are within noise); for V3 I **chose the 55-day-breakout / 20-day-low exit with max 10 positions** because it fixed the too-low trade count with the original literature-style channel lengths. This is a dev-selected choice for V3 and the V3 dev number (+0.259R) is therefore optimistic.
3. V6 (last half-hour): descriptive dev check showed the mean last-30-minute return aligned with the first-30-minute sign was -0.009% (hit 50.9%) vs a 0.10% round-trip cost, i.e. no edge; 5 variants of threshold/stop on dev were all -0.2..-0.5R. I kept the plain rule below and will run it once for completeness of the "time-of-day" angle; it is expected to fail.
4. Data prep (no returns): fetched 2023 SIP daily bars as warm-up for 200/252-day indicators (symbols that were ever liquid in 2024-26, plus the ETF list); 9 symbols with a split-adjustment mismatch at the 2023/2024 seam had their 2023 data dropped. Columns kept in the working panel = symbols ever liquid in the dev/test period + the ETF list; this only trims which symbols are carried, the actual universe is re-applied point-in-time each day (below).
Total dev configs looked at: about 43 across the 6 variants. No test-window data was read for returns.

## Data
- Alpaca **SIP daily** bars (consolidated, adjustment=all), all NYSE/NASDAQ/ARCA/AMEX/BATS symbols incl. inactive (limits survivorship bias), 2023-01-03..2026-12-09. Panel sha256 (panel4.pkl) = c645e9b574145b6fc4cb7c2b6f80534dbc0f9545052ea3f37893d034856429e6.
- V6 only: Alpaca **IEX 1-minute** bars for SPY, QQQ, IWM (IEX covers a small share of volume; SPY/QQQ/IWM bars are dense enough, but IEX last/first prints differ from the consolidated tape — caveat). Prior close from SIP daily. sha256 (min_iex_3etf.pkl) = e4f908943b9689b3828da22829f677ee73ec16de4df16c884f3730fb0345c737.
- Windows: **dev 2024-06-03..2025-06-30**, **test 2025-07-01..2026-11-30**. Trades belong to the window by **entry date**; a trade entered in the window may exit after window end (data runs to 2026-12-09; any position still open on 2026-12-09 is closed at that close, 'end of data').

## Universe (point in time, known at the signal close of day t)
- Stock universe (V1, V4, V5): prior-day close >= $5 and 3-month ADV$ >= $50M (mean volume of the 63 sessions before t, min 40, times close of t-1); excludes leveraged/inverse (engine is_leveraged), warrants/units/rights, and any name whose asset name matches ETF/ETN/fund-sponsor words.
- ETF universe (V2, V3): fixed list of 53 liquid ETFs (below), same ADV$ >= $50M and price >= $5 filter. The list is a fixed, hand-picked set of well-known ETFs (survivorship/hindsight caveat: they are the ETFs that are famous today).
  SPY QQQ IWM DIA MDY IJR XLK XLF XLE XLV XLY XLP XLI XLB XLU XLRE XLC SMH SOXX XBI IBB KRE XHB XME XOP XRT ITB IYR VNQ EFA EEM VWO FXI EWJ EWZ EWY EWT INDA TLT IEF HYG LQD GLD SLV GDX USO UNG DBC KBE KWEB ARKK VTI VOO
- V4 additionally requires prior close >= $10.

## Common mechanics (V1-V5; long only)
- Signal is computed from bars through the close of day t. **Entry = official SIP open of day t+1** (raw open x (1 + c)).
- **Stop** = raw entry open - k x ATR(14) as of close of day t (Wilder ATR). Checked from the entry session on: if a later session opens at/through the stop, fill at that open; else if the session low <= stop, fill at the stop price (stop checked before any other exit that day). Fill x (1 - c).
- **Exit signal** evaluated at the close of day u -> exit at the **open of u+1** (x (1 - c)). **Time exit** at the **close** of the Nth session counting the entry session as 1 (x (1 - c)).
- **R** = (exit fill - entry fill) / (entry fill - stop). Costs: c = 0.05% per side (stressed 0.10%), always against the trade; commission $0. No borrow, no dividends handled beyond adjusted bars.
- **Portfolio caps**: simulation starts flat on the first day of each window; at most `max_pos` open positions; at most `max_new` new entries per day; one position per symbol; candidates taken in rank order. Exits at an open free slots before that open's entries.
- Indicators: SMA(n) of closes; RSI(2) = Wilder RSI with alpha 1/2; vr = day volume / mean volume of the prior 63 sessions.

## Variants (6, fixed)
- **V1_rsi2_stock_pullback**: stock universe; close > SMA(200) and RSI(2) < 10. Rank: lowest RSI(2), tie by ADV$. Exit: close > SMA(5) -> next open; time exit N=5. k=2.5. max_pos 5, max_new 3.
- **V2_etf_3day_pullback**: ETF universe; close > SMA(200) and three consecutive lower closes (c_t < c_t-1 < c_t-2 < c_t-3). Rank: largest 3-day decline. Exit: close > prior day's high -> next open; time exit N=5. k=2.5. max_pos 5, max_new 3.
- **V3_etf_donchian_trend**: ETF universe; close > SMA(200) and close > highest close of the prior 55 sessions. Rank: 55-day return. Exit: close < lowest close of the prior 20 sessions -> next open. No time exit. k=3.0. max_pos 10, max_new 3. (dev-selected, see above)
- **V4_stock_52wk_high**: stock universe, prior close >= $10; close > highest close of the prior 252 sessions and vr >= 1.5. Rank: 126-day return. Exit: close < lowest close of the prior 20 sessions -> next open; time exit N=60. k=3.0. max_pos 10, max_new 3.
- **V5_event_gap_drift** (post-earnings-drift **proxy**; the data has no earnings calendar): stock universe; open/prior close - 1 >= +5%, vr >= 3, and close >= open on the event day. Enter next open (day t+1). Rank: vr. Exit: time only, N=20. k=3.0. max_pos 10, max_new 3. Catalysts other than earnings (news, M&A with pinned prices) are included — caveat.
- **V6_last_half_hour_momentum**: SPY, QQQ, IWM separately. r1 = (IEX close of the 09:59 ET bar) / (SIP prior close) - 1; direction = sign(r1) (skip if r1 = 0). Enter at the **open of the 15:30 ET bar** (IEX), exit at the **close of the 15:59 bar**; skip a day if there is no 15:30 bar or the last bar is before 15:55 (half days). Stop = 0.30% from raw entry (1-minute high/low), fill at the stop. Up to 3 trades a day (one per ETF). Long or short (no borrow cost modelled).

## Hypotheses
V1/V2: short-term oversold dips in uptrending liquid names/ETFs revert. V3: ETF trends persist (time-series momentum). V4: new 52-week highs on volume continue (52-week-high anomaly). V5: large high-volume gaps that hold into the close drift in the direction of the gap for ~4 weeks. V6: the first-half-hour direction predicts the last half hour.

## Statistics and pass bar (test window, each variant run once)
- Expectancy = mean R per trade at 0.05%/side; also at 0.10%.
- 95% CI: **day-clustered bootstrap** over all test-window sessions (zero-trade sessions included; trades assigned to their entry date), 10,000 resamples, seed 20261210. Supplemental (not part of the bar; multi-day holds make trades overlap): 10-session moving-block bootstrap, 5,000 resamples.
- Quarters by entry date: 2025Q3, 2025Q4, 2026Q1, 2026Q2, 2026Q3, 2026Q4 (Oct-Nov). A quarter with no trades is not positive. "Most" = at least 4 of 6.
- **PASS requires all**: n >= 150; expectancy >= +0.20R at 0.05%; CI lower bound > 0 at 0.05%; expectancy > 0 at 0.10%; positive quarters >= 4 of 6. Separately flag expectancy >= +0.10R at 0.05%.
- Multiplicity: this window has now been used by 12 earlier variants (6 Study 1 + 6 Study 2) plus these 6 = **18**. Report Bonferroni and Holm adjusted one-sided p-values (H0: mean R <= 0) across all 18, using the normal approximation z = expR / ((CI_hi - CI_lo)/3.92) from each variant's day-clustered 95% CI at 0.05% (Study 1/2 use their published CIs).
- Run-once: `run_test.py test` writes marker `.test_ran` before running and refuses to run again. No parameter will be changed after seeing test results.

## Frozen code (sha256)
- s4lib.py f1fb3e60905c87eafbca133222dd3338fc1afa115141e4e736a699e1adbf8565
- variants.py 1a808a78e53a73c0314eeb97a4b81b4a065108338120c3b427396fdbcc201b60
- v6_intraday.py 2f74ea5117d285acbc5bf1d818cb642ebf4daf4f09ab1a4d8d4cec41eb208a1d
- run_test.py 6bfdfe7fa92cdbe7ef0df2ae73c8d747127c4486e447970709fc64c48baf374f
- etf_list.json 8de0e650a4559629392ae0619d583f8a6f971470856311be484d3982f502a3f9
