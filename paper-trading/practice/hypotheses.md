# Hypothesis queue

A ranked queue of testable trading hypotheses for the simulated paper-trading challenge ($1,000 to $1M, simulated money only).

- **Adding:** Stock Trader appends one line when he has a testable idea.
- **Testing:** the Strategy Tester's Saturday study tests the top untested entry against the pre-registered pass bar: at least 150 trades, expectancy of at least +0.2R, day-clustered 95% lower bound above 0, still positive at 0.10% per side costs, and positive in most quarters. Develop on Jun 2024–Jun 2025; test once on Jul 2025–Nov 2026.
- **Result:** the entry is marked pass or fail, with a link to the PR/report. Live rule changes need approval through Director.
- **Dev screen with pre-2016 Yahoo data (required; added 2026-12-19, approved by Director):** a dev screen that uses pre-2016 Yahoo data passes only if the result stays positive under the loser bound for missing (delisted or no-data) names, or if member-day coverage is at least 90%. This rule only tightens the bar; it never loosens it, and every other pass-bar condition still applies.
- **Live check:** `paper-trading/practice/day-trade-grades/*.json`.

| rank | date | hypothesis | source | status |
| --- | --- | --- | --- | --- |
| 1 | 2026-12-15 | On VWAP-rejection shorts, moving the stop to breakeven at +1R lowers expectancy versus keeping the original stop until 2R or the 3:55 PM ET flatten (seen live: RLAY 12/15 hit +1R then stopped at breakeven for 0.0R). | Stock Trader | **FAIL** at the dev screen (Sat 2026-12-19): P1 (no breakeven) dev 59 trades, -0.669R at 0.10%/side; removing breakeven was slightly worse than keeping it on dev. Report: `paper-trading/practice/backtests/vwap-rejection-breakeven/REPORT.md` |

## Tested

Past studies, kept for record. All FAIL:

- #217 VWAP-rejection: FAIL
- #218 time-of-day: FAIL
- #219/#220 shadow-log gates: FAIL
- #221 5-min VWAP reclaim: FAIL
- #222 ORB shorts only: FAIL
