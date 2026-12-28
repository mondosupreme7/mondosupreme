# Pre-registration: day-trade engine backtest (paper only, informational, not advice)
Written 2026-12-09 23:40 EST, **before** any simulation of the test window (2025-07-01 to 2026-11-30). The dev window (2024-06-03 to 2025-06-30) was used only to debug the harness. No rule parameter was chosen from dev results.

## Frozen code
- sim.py sha256 0ac02c7c68a9c8ef4f740604e542486834f0e8c69efb367511fbda891e18b0af
- evaluate.py sha256 de4e5bee441bc4be0fe7d20521b69a987786691ec6dae500194fb23478052fae
- prep_days.py sha256 3d49e72c73c3bcb31ccf991e99b72d3f99d7756685496aef794881c57a3872a9
- Rules: engine dtlib.R (rules v1.1) read from mondosupreme7/mondosupreme-recipes main via the connector, unchanged.

## Harness changes made during dev (fidelity/debugging only, none chosen from returns)
1. Blocked-signal counter deduped per (symbol, setup, reason), as the engine does (reporting only).
2. RVOL uses the first 5-min IEX bar vs the prior 9 sessions only. IEX premarket volume is near zero (MOD +23.7% gap on 2026-12-09: 100 IEX shares before 9:30), so the engine's premarket RVOL leg cannot be measured on IEX. Found by a validation replay of Dec 1-9, 2026 against the live ledger (CPRT short ORB 10:05 -1.03R vs live 10:06 -1.03R; HRL long VWAP reclaim flatten +0.97R vs live +0.97R; DOCU short VWAP rejection stop -1.07R vs live -1.09R with no coverage filter).

## Data
- Universe, 3-month ADV (>= $50M), price (>= $5), gap (>= 3% open vs prior close), Rule 201 prior day, SPY prior close vs 20-day: Alpaca SIP **daily** bars (consolidated; free tier serves historical SIP), all NYSE/NASDAQ/ARCA/AMEX/BATS symbols incl. inactive ones. Leveraged/inverse excluded with the engine's is_leveraged(); warrants/units/rights excluded.
- Intraday: Alpaca **IEX 1-minute** regular-session bars. RVOL is IEX/IEX.
- **Primary spec: name-days with < 85% of regular-session minutes on IEX are excluded before the top-8 ranking** (as planned in day-trade-expectancy-2026-12-09.md). **Sensitivity (reported, never used to pick): no coverage filter.** Known issue: the 85% filter excluded 61% of RVOL-qualified candidates in dev and removes some names the live engine traded (TDS, AGCO had 36% IEX coverage).
- Sizing on a fixed $1,000 base each day (so the trade list does not depend on the equity path); R is per-share as in the ledger.

## Variants (6, fixed)
- V0 baseline v1.1.
- V1 ORB only in the direction of the first 5-min candle (close of 9:34 bar vs 9:30 open; equal = no ORB), no 2R target on ORB trades (breakeven at +1R kept, flat 3:55). VWAP setups unchanged.
- V2 skip any entry whose stop is < 0.8% of entry price (cost filter).
- V3 VWAP rejection shorts removed.
- V4 1% risk per trade instead of 2%.
- V5 V1 + V2 + V3 combined.

## Costs
0.05% per side (book model) and 0.10% per side, everything else equal.

## Statistics and pass bar (test window, primary spec)
- Expectancy = mean R per trade. 95% CI: day-clustered bootstrap over all test sessions (zero-trade days included), 10,000 resamples, seed 20261209.
- Quarters: 2025Q3, 2025Q4, 2026Q1, 2026Q2, 2026Q3, 2026Q4 (Oct-Nov). A quarter with no trades counts as not positive.
- PASS needs all of: n >= 150; expectancy >= +0.20R at 0.05%; CI lower bound > 0 at 0.05%; expectancy > 0 at 0.10%; positive in more than half of the quarters (>= 4 of 6).
- Six variants are tested, so a single pass at 95% would still be weak evidence (the multiple-testing caveat is reported either way).
- The test window is run once per spec (evaluate.py writes a marker and refuses a second run).
