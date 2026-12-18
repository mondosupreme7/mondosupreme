# Pre-registration: SPY swing-gate reopen study (paper only, informational, not advice)

Written 2026-12-18 (ET), before any swing entry in this study was simulated under any gate variant.
Simulated money only. No brokerage order, account or alert call. The swing gates and `scripts/swing-params.json` are not changed.
Every variant below is the same as or stricter than the current gate; none loosens it.

## Question
Stock Trader's 2026-12-17 study (`paper-trading/study-2026-12-17.md`, evening idea 1) proposes that new official swing entries
be allowed only after SPY closes >= 2% above its 200-day SMA, or after two straight closes above it, instead of after a single close
at or above the 200-day. Does either tighter reopen rule improve the results of the swing entries the engine actually takes?

## Current gate (baseline), from code
- `scripts/update-oversold-stocks.py` `regime_slots()` / `regime_block()`: SPY close vs its 200-day SMA on raw closes
  (`market_from_bars`). `vsSma200 < 0` -> 0 official picks (gate closed). Otherwise up to `picks.listSize` = 5, or
  `picks.cautiousListSize` = 2 when SPY is under its 50-day. The gate is memoryless: it reopens on the first close at or above the 200-day.
- Ledger rule (`paper-trading/ledger.json` rules.regime): "No new official entries when SPY is under its 200-day; at most two when SPY is under its 50-day."
- Official entries = `official_picks()`: swing-eligible rows (`finalize_swing`, all hard gates incl. earnings within 7 days, sector cap 1), ranked by swing score.

## Replay
- Point-in-time replay of the live scan functions (`analyze`, `build_flags`, `finalize_swing`, `official_picks`, `evaluate_picks`), as in
  `scripts/replay-swing-scan.py`. Signal at the session close; the gate uses that same close. Fills, stops, targets and the 8-day time stop
  follow the live pick evaluator. R per trade as `_trade_r` (costs on both sides, divided by fill-to-stop risk).
- The replay ignores positions already open, as `replay-swing-scan.py` does.
- Each variant replaces only the regime slot rule with its gate state for that session; the cautious cap under the 50-day is unchanged.
- Data: Alpaca SIP daily bars, split-adjusted (not dividend-adjusted), for the listed universe incl. inactive symbols; see REPORT for the source record.

## Gate variants (6, fixed)
State is tracked from 2016-10 onward. On the first session with a 200-day SMA the state equals the baseline (open iff close >= SMA200).
All variants close on any close below the 200-day. "Above" means close > SMA200; "at or above" means close >= SMA200.
- **V0 baseline**: open iff the close is at or above the 200-day (current rule).
- **V1 A (2% band)**: while closed, reopens only on a close >= 2% above the 200-day.
- **V2 B (2 closes)**: while closed, reopens only after two straight closes above the 200-day.
- **V3 A-or-B**: while closed, reopens on a close >= 2% above the 200-day, or after two straight closes above it.
- **V4 A neighbor (1.5% band)**: as V1 with 1.5%.
- **V5 A neighbor (2.5% band)**: as V1 with 2.5%.
(The B neighbor, 3 closes, is not included because of the 6-variant cap; B's stability is judged against V3 and baseline only.)

## Windows and costs
- Dev: signals 2024-06-03 to 2025-06-30. Test: signals 2025-07-01 to 2026-11-30, run once.
- Long history (supporting context only, not part of the bar): signals 2017-01-03 to 2024-05-31.
- A trade belongs to the window of its signal (pickedOn) session.
- Costs 0.05% per side (primary), 0.10% per side (stress).

## Statistics
- Expectancy = mean R per closed, filled trade. 95% CI: bootstrap clustered by signal day, 10,000 resamples, seed 20261218.
- Quarters: calendar quarters of the signal date; a quarter with no trades is not positive. "Most" = more than half.
- Walk-forward: split the window's sessions into two halves by time; expectancy at 0.05% > 0 in both halves.
- Neighbor stability: for V1, V4 and V5 must both have expectancy > 0 at 0.05%; for V2, V3 must have expectancy > 0.
- Blocked-trade analysis: baseline trades whose signal session is closed under the variant; count, mean R, total R.

## Pass bar (test window)
PASS needs all: n >= 150; expectancy >= +0.20R at 0.05%; day-clustered 95% lower bound > 0; expectancy > 0 at 0.10%;
positive in most quarters; walk-forward; neighbor stability. A variant must also beat baseline expectancy to be worth proposing.
If n < 150 the verdict is FAIL (insufficient sample), stated plainly. Dev and long history are reported, not gates.

## Data source record (added 2026-12-18 after the runs; the registered variants, windows, costs and bar above are unchanged)
- Prices and volume, all symbols and SPY, 2016-01-04 to 2026-12-17: Alpaca **SIP** daily bars, split-adjusted, not dividend-adjusted
  (the gate uses raw closes). Robinhood daily bars are real only from about mid-2023 and each reply is capped near 20 KB, so the
  full-universe history and the pre-2017 warm-up came from the harness's Alpaca source.
- Robinhood (read-only market data) cross-check of SPY daily closes: 791 overlapping sessions from 2023-06-01, median absolute
  difference 0.000%, max 0.605%. Robinhood also supplied sectors (fundamentals, current classification) and earnings report dates
  (earnings calendar) for the 7-day earnings gate, in the dev, test and long windows.
- Universe: current swing universe (`scripts/universe.json`, 5,090 names) plus 632 inactive listed common/ordinary/ADR names, to limit survivorship bias. ETFs excluded.
