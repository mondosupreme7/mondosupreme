# Pre-registration: VWAP-rejection shorts, breakeven stop at +1R vs keeping the original stop (PAPER-ONLY study)
Written Sat 2026-12-19, about 9:15 AM ET, before any return for this exit change was computed or viewed. No trade counts for this study were run either. Simulated money only. A study, not a rule change; no live rule, gate or workflow changes. Swing gates unchanged.

## 1. Hypothesis and why this one
- **Queue:** rank 1 in `paper-trading/practice/hypotheses.md` (Stock Trader, 2026-12-15), the only untested entry: "On VWAP-rejection shorts, moving the stop to breakeven at +1R lowers expectancy versus keeping the original stop until 2R or the 3:55 PM ET flatten (seen live: RLAY 12/15 hit +1R then stopped at breakeven for 0.0R)."
- **Stock Trader briefs this week:** the prereg-*.md briefs in his store (rubber band, Lag 7, SetupAlpha, turn of the month, Double 7, Dojidad, catalyst gap/dilution, memecoin, breadth gate) are all already studied (#260, #261, #266-#271) or parked (breadth gate, under the no-rescue rule). No new, un-backtested swing-entry rule from Stock Trader this week, so the queue entry is next.
- **Prior knowledge disclosed:** PR #217 (Dec 12) tested the VWAP-rejection setup itself (drop it / SPY-below-VWAP gate). Its baseline already used breakeven at +1R. Reported there: VWAP-rejection shorts, IEX cov>=85%, dev 59 trades -0.397R, test 120 trades -0.019R (CI -0.271 to +0.239); SIP test 160 trades -0.135R. So the test window has been seen for the baseline exit, and the setup is near zero or negative. This study changes only the exit of those shorts; the breakeven-vs-original comparison itself has not been computed. The #217 dev count (59) is below the 75-trade screen floor, so the dev screen is likely to stop on sample size. Recorded now, before running.
- **No-rescue note:** this is an exit-management change on a setup that failed in #217, not a filter or gate. Even if removing breakeven improves the shorts, the changed rule can pass only by clearing the absolute bar itself (below). An improvement over a failing baseline is not a pass.

## 2. Rules (engine rules v1.1 as ported in `study1-sip/sim.py`; unchanged except the named exit)
- Entries, watchlist (top 8 by |gap| x min(RVOL,10), coverage >= 85%), SPY gates, short gates ($10 min, Rule 201, below own VWAP), stops, 2R target, 15:55 ET flatten, blackouts, max 3 trades / 2 open, 2% risk: unchanged.
- **Current breakeven rule (P0):** after entry, once a 1-minute bar trades at or beyond +1R in the trade's favour (checked after the stop and target checks on that bar; not on the entry bar), the stop moves to the entry price. Applies to every setup.
- **P1 (primary candidate):** for VWAP-rejection shorts only, the breakeven move never happens; the original stop stays until the 2R target, the stop, or the 15:55 flatten. All other setups keep P0's breakeven.
- 1R = entry-to-planned-stop distance. R is net of costs on both sides (the simulator's per-side slippage).

## 3. Variants (6, cap 6). Only P1 can pass.
| ID | Rule (VWAP-rejection shorts unless stated) |
|---|---|
| P0 | baseline: breakeven at +1R (current rules) |
| **P1** | **no breakeven; keep the original stop until 2R or 15:55** |
| P2 | breakeven at +0.5R |
| P3 | breakeven at +1.5R |
| P4 | breakeven at +1R only after a completed 1-minute close at or beyond +1R |
| P5 | no breakeven on any setup (book-wide reference) |
P2 and P3 are the +/-0.5R neighbours of the +1R trigger, used for neighbour stability.

## 4. Windows
- Intraday idea. The harness holds Alpaca 1-minute bars only from 2024-06-03 to 2026-12-09 (633 sessions), so the short harness windows apply: **dev 2024-06-01 to 2025-06-30** (269 sessions), **test 2025-07-01 to 2026-11-30** (357 sessions), touched once and only if the dev screen passes. Here the test window is also the required Jul 2025-Nov 2026 check.

## 5. Data and sources
- **Robinhood (read-only `get_equity_historicals`, probed 2026-12-19 before any result):** SPY 1-minute bars on 2025-03-03 came back as interpolated filler (105 of 106 returned bars flagged interpolated, volume 0). 2026-11-16 returned real bars, and each response is cut at about 20 KB. So Robinhood minute history does not cover the dev window and is not used for any result.
- **Primary:** Alpaca IEX 1-minute regular-session bars, the harness cache `/workspace/dt-backtest/data/days`, coverage >= 85% (the #217 primary spec and the feed the live engine reads).
- **Sensitivities, reported and never used to choose:** Alpaca SIP 1-minute bars (`days_sip`, coverage >= 85%), and IEX with no coverage filter.
- Watchlist inputs (gap, RVOL, ADV, Rule 201) come from Alpaca SIP daily bars as built by the harness. No relative-volume input beyond the harness watchlist. Every input is point-in-time (prior sessions plus completed bars up to the decision minute).
- **Coverage:** report the share of candidate name-days with coverage >= 85% per window and source. The universe is each day's gap candidates, picked from names trading that day, so missing or delisted names are not a material source of bias here; the coverage share and a loser bound (missing candidate name-days imputed as -1R trades at the observed VWAP-rejection trigger rate) are reported anyway. No pre-2016 Yahoo data is used, so the pre-2016 loser-bound screen rule does not apply.

## 6. Evaluation unit and controls
- **Unit:** the VWAP-rejection short trades of each variant (setup == 'VWAP rejection'). Book-level results are reported as secondary.
- **Controls (P1 must beat both):**
  - (a) **Random-entry control:** on the same session and the same watchlist name as each P1 VWAP-rejection short, enter short at the open of a random minute between 10:00 ET and the last-entry time, with the same stop distance in % of price as the matched trade, and the same P1 exit (original stop, 2R target, 15:55 flatten), same costs. 1,000 draws. p = share of draws with mean net R >= P1's; must be < 0.05.
  - (b) **SPY comparison:** SPY's return from the entry minute to the exit minute of each trade, signed for a short position in SPY (minus SPY's return), in R units of the trade's own 1R. P1's mean net R must exceed this.
  - Also reported: P0 on the same trades (paired difference P1 - P0, day-clustered CI), which answers the queue's directional question.
- **Costs:** 0.05% per side, stressed at 0.10%, and 0.15% reported. Verdict requires positive at 0.10%.

## 7. Post-publication dev screen (dev only)
Stop before the test window if P1's VWAP-rejection shorts on dev number **fewer than 75**, or their mean net R at **0.10%/side is <= +0.05R**.

## 8. Pass bar (P1 only, test window, touched once; all must hold)
1. At least 150 VWAP-rejection short trades.
2. Mean net R >= +0.2R at 0.05%/side.
3. Day-clustered bootstrap 95% CI lower bound > 0.
4. Mean net R > 0 at 0.10%/side.
5. Positive in most calendar quarters.
6. Beats controls (a) and (b), and beats P0.
7. Walk-forward: 6-month train / 3-month test segments across dev+test; in each segment pick the best of P0-P4 on train, report pooled out-of-sample; and +/-1-step neighbour stability (P2, P3 within the same sign and not collapsing).
8. Positive on Jul 2025-Nov 2026 on its own (same as the test window here).
Any failure is reported as FAIL. No tuning on the test window, and no change to the bar afterwards.
