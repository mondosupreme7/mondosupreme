# Pre-registration: opening-gap fade vs continuation + SPY-200d regime (study 2, paper only, informational, not advice)

Written 2026-12-10 (ET), **before** any simulation of any variant in this study, on either window.
Context: study 1 (day-trade engine v1.1, ORB / VWAP setups) found no edge: all 6 variants failed the test window; baseline 640 trades, +0.039R (results/REPORT.md).
This study deliberately avoids ORB/VWAP tweaks. Angle: **daily opening-gap behavior** (fade vs continuation), a **market-regime filter (SPY vs 200-day)**, and **multi-day post-gap mean reversion**.

Prior look at data (disclosed): before writing this file I computed dev-window-only (2024-06-03 to 2025-06-30) descriptive open-to-close drift of liquid |gap| >= 3% name-days, **without stops, costs, or R**, to choose the angle: gap-ups -0.73% (SPY below 200d -1.09%, above -0.27%); gap-downs +0.20%. I also checked SPY/liquid overnight drift in dev (+0.04-0.05%/night, below the 0.10% round-trip cost), so overnight was dropped. No test-window (2025-07-01 onward) data was examined for returns. The fixed 4% stop below was chosen from the dev median adverse excursion (~2%), not from returns.

## Data
- Alpaca SIP **daily** bars (consolidated; adjustment=all), all NYSE/NASDAQ/ARCA/AMEX/BATS symbols incl. inactive, 2024-01-02 to 2026-12-09, cached in /workspace/dt-backtest/data/daily_sip*.pkl. SPY 2023 daily SIP added for the 200-day warm-up (/workspace/gap-study/spy_2023.json). No IEX intraday bars are used (a daily open/close design avoids the IEX 85%-coverage problem).
- Windows: **dev 2024-06-03 to 2025-06-30** (sanity checks only), **test 2025-07-01 to 2026-11-30** (run once).

## Universe (point in time, known at the open)
- Prior close >= $5; 3-month ADV$ (mean volume of prior 63 sessions, min 40, x prior close) >= $50M.
- Excludes leveraged/inverse (engine is_leveraged) and warrants/units/rights.
- Gap = SIP official open / prior SIP close - 1. Qualifies if |gap| >= 3%.

## Common trade mechanics (all variants)
- One trade per qualifying name-day; enter at the **SIP official open** of the gap day. No ranking cap, no daily trade cap, no SPY-VWAP or 20-day filter, no Rule 201 filter (all recorded as deviations from the live book).
- **Stop: 4% of the raw open against the position** (long: open x 0.96; short: open x 1.04). **No profit target.**
- Exit: stop if touched, else at the close of the exit session (same day, or the 5th session for G6).
- Stop fills: if a later session opens through the stop, fill at that open; otherwise fill at the stop. On the entry session the open cannot be through the stop.
- Costs: slippage c per side on entry and exit (c = 0.05% base, 0.10% stress), always against the trade. Commission $0. No borrow fees (limitation for shorts).
- **R** = net P&L per share / planned risk per share, planned risk = |entry fill - stop price| (same convention as the book/ledger).

## Variants (6, fixed)
- **G1_gap_up_fade_short**: gap >= +3% -> short at open; exit at same-day close.
- **G2_gap_down_fade_long**: gap <= -3% -> long at open; exit at same-day close.
- **G3_gap_continuation**: gap >= +3% -> long; gap <= -3% -> short; exit at same-day close.
- **G4_gap_up_fade_short_riskoff**: G1 only on days when SPY's prior close < SPY's 200-day SMA (prior close).
- **G5_gap_up_fade_short_riskon**: G1 only on days when SPY's prior close >= SPY's 200-day SMA (prior close).
- **G6_gap_down_long_5session**: gap <= -3% -> long at open; exit at the close of the 5th session counting the entry day (t..t+4), stop 4% below the entry open, checked every session.

## Hypotheses
- H-fade: large opening gaps partly retrace during the day (gap-up fade short; gap-down fade long), so G1/G2/G4/G5 have positive expectancy.
- H-continuation (opposite): gaps continue intraday, so G3 is positive.
- H-regime: gap-up fades are stronger in a risk-off market (SPY below 200d), so G4 > G5.
- H-multiday: gap-downs mean-revert over several sessions (G6).

## Statistics and pass bar (test window)
- Expectancy = mean R per trade at 0.05%/side.
- 95% CI: **day-clustered bootstrap** over all sessions in the window (zero-trade sessions included), resampling sessions with replacement, 10,000 resamples, seed 20261210.
- Quarters by entry date: 2025Q3, 2025Q4, 2026Q1, 2026Q2, 2026Q3, 2026Q4 (Oct-Nov). A quarter with no trades counts as not positive. "Most" = at least 4 of 6.
- **PASS requires all**: n >= 150; expectancy >= +0.20R at 0.05%; CI lower bound > 0 at 0.05%; expectancy > 0 at 0.10%; positive quarters >= 4 of 6.
- Multiple testing: 6 variants here plus 6 in study 1 = 12 looks at this test window; even a single pass at 95% is weak evidence.
- Dev is used only for sanity checks (fill logic, counts, data quality). No parameter will be changed after seeing dev or test results. The test window is run exactly once (marker file `.gap_test_ran`).
