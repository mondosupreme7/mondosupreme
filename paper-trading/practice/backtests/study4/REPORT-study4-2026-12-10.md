# Study 4 report — mean reversion, ETF trend, 52-week-high momentum, event-gap drift, last half hour (paper only, simulated money, not advice)

Run 2026-12-10 (ET). Pre-registration: `PREREGISTRATION-study4-2026-12-10.md` (written before the test run; run-once marker `.test_ran`). Test window 2025-07-01..2026-11-30 (351 sessions), each variant run exactly once. Nothing committed or pushed; no live rules changed; swing gates untouched.

## Result: all 6 variants FAIL the pass bar. Nothing is a credible +0.10R setup.
Costs 0.05%/side (stress 0.10%). CI = day-clustered 95% bootstrap at 0.05% (the bar's CI). "Block CI" = supplemental 10-session block bootstrap (trades overlap in multi-day holds).

| Variant | Trades | Exp R @0.05% | Exp R @0.10% | Day-clustered 95% CI | Block CI | Pos. quarters | Pass bar | >= +0.10R? |
|---|---|---|---|---|---|---|---|---|
| V1 RSI(2)<10 pullback, stocks above 200d | 517 | -0.029 | -0.042 | [-0.076, +0.016] | [-0.077, +0.010] | 1/6 | FAIL | no |
| V2 3-down-days pullback, ETFs above 200d | 346 | +0.029 | +0.005 | [-0.031, +0.088] | [-0.036, +0.085] | 3/6 | FAIL | no |
| V3 55-day breakout trend, ETFs (10 pos) | 94 | +0.380 | +0.354 | [-0.096, +1.000] | [-0.256, +1.046] | 4/6 | FAIL (n<150, CI) | yes, but not credible |
| V4 52-week-high + volume, stocks | 137 | +0.183 | +0.175 | [-0.089, +0.488] | [-0.105, +0.552] | 3/6 | FAIL (n<150, CI, quarters) | yes, but not credible |
| V5 event-gap (earnings proxy) drift, 20 days | 205 | -0.029 | -0.036 | [-0.182, +0.132] | [-0.179, +0.120] | 1/6 | FAIL | no |
| V6 last-half-hour momentum SPY/QQQ/IWM | 1058 | -0.287 | -0.501 | [-0.332, -0.241] | [-0.329, -0.239] | 0/6 | FAIL | no |

Per-check failures: V1 fails exp>=0.20, CI, 0.10% cost, quarters. V2 fails exp>=0.20, CI, quarters. V3 fails n (94) and CI. V4 fails n (137), exp>=0.20 (+0.183), CI and quarters. V5 fails exp, CI, 0.10% cost, quarters. V6 fails everything.

### The two "+0.10R or better" flags are not real evidence
- **V3 (+0.38R, n=94)**: driven by a handful of outliers. Top trade is SLV at +17.5R (2025-09-03); top 5 trades are +17.5, +5.9, +5.7, +5.3, +3.6R. Excluding the top 5 the mean is **-0.026R**; median trade is -0.30R. By quarter: +1.97, +0.20, +0.26, +0.88, then **-0.51 and -0.71R in the last two quarters**. The V3 parameters were also dev-selected (disclosed in the pre-registration), and n=94 is below the 150-trade floor, so it is underpowered by design with a 53-ETF universe.
- **V4 (+0.18R, n=137)**: also outlier-driven (BE +11.3R, WDC +8.1R, CIEN +6.4R...). Excluding the top 5 the mean is **-0.098R**; median -0.45R; the last three quarters are all about -0.27 to -0.31R; 15 time-exit trades averaged +4.6R, the rest were negative. n<150.
These are classic trend/momentum payoff shapes (about 33-43% winners, a few huge winners). They *might* have a small positive expectancy, but this window cannot distinguish it from zero (CI lower bounds about -0.09), and both lost money in the most recent three quarters.

## Multiplicity: 18 looks at this test window (6 Study 1 + 6 Study 2 + 6 here)
One-sided p-values (H0: mean R <= 0) via z = exp/((CI_hi - CI_lo)/3.92) at 0.05%/side. Bonferroni (x18) and Holm give **1.00 for every variant**; the smallest raw p in the whole family is V3 at 0.087, then V4 0.107, G4 (Study 2) 0.142, V2 0.166. Nothing survives even a single-test 5% threshold (z>1.645), let alone 18 looks. Full table: `summary_study4_test.json` -> `meta.multiplicity`.

## Dev-only look done before pre-registering (disclosed; also in the pre-registration)
Dev window 2024-06-03..2025-06-30 only; no test-window returns were looked at.
1. Full-engine runs of the 5 daily variants at default literature parameters: V1 +0.055R (n=397), V2 +0.032R (240), V3 -0.100R (n=50, too few trades), V4 +0.019R (118), V5 -0.109R (151).
2. A one-at-a-time parameter look of 27 configs (+5 more for V3 because n was too low): `dev_grid_log.txt`. I kept defaults for V1, V2, V4, V5. For V3 I chose the 55/20 channel with 10 positions (dev +0.26R, n=85), so V3's dev number was optimistic by construction. V3's test result (+0.38R) was still outlier-driven.
3. V6: dev descriptive aligned-return -0.009% vs 0.10% round trip, and 5 stop/threshold variants all -0.2..-0.5R. Run on test once anyway, to cover the time-of-day angle; it failed as expected.
~43 dev configs in total. Dev -> test: V1 +0.055 -> -0.029R; V2 +0.032 -> +0.029R; V4 +0.019 -> +0.183R (noise); V5 -0.109 -> -0.029R.

## Caveats
- **Test window is reused**: it has now supported 18 looks, so its power as a clean holdout is reduced; any later pass should be confirmed on genuinely new data (forward paper trading).
- **V5 is only an earnings proxy**: no earnings calendar in the data, so the event is "gap >= 5% on >= 3x volume, closing at or above the open". It includes non-earnings news and pinned-price M&A. Real PEAD (with surprise data) was not tested.
- **V3/V4 are low-power**: 94 and 137 trades, positive skew (few big winners); with heavy-tailed R the CI is wide (V3 [-0.10, +1.00]). They would need several more years or a larger/more diversified universe to decide.
- **V6 uses IEX 1-minute bars** (thin share of volume; IEX last prints can differ from the consolidated tape) and 0.05%/side costs, which are conservative for SPY/QQQ (real spreads are ~0.01%) — but at a 0.30% stop the 0.10% round-trip cost alone is ~-0.33R, so a tail-of-day effect of a few bp can't survive that cost model. The descriptive aligned return was about zero in both windows. V6 only covers one intraday variant, not every time-of-day effect.
- **Universe and survivorship**: stocks use all NYSE/NASDAQ/ARCA/AMEX/BATS names incl. inactive, point-in-time liquidity; the ETF list is hand-picked (famous ETFs, hindsight bias). Adjusted prices (adjustment=all) are used; 9 symbols with a 2023/2024 split-adjustment mismatch lost their 2023 warm-up data.
- **Daily bars, next-open fills**: entries and signal exits at official opens with 0.05%/side slippage; stops assumed to fill at the stop price (open if gapped through), which can be optimistic in fast markets. No borrow/short fees (only V6 shorts), no dividends/taxes, no capacity or market-impact model. Opens of small/mid caps on the SIP can be wide; ADV >= $50M limits but doesn't remove this.
- **Caps affect counts**: max 5 (V1, V2) or 10 (V3, V4, V5) open positions, max 3 new per day, rank-ordered picks. Results aren't comparable to uncapped Study 2 trade counts. Trades overlap in time and are correlated within days (market-wide pullbacks), so the day-clustered CI may be slightly narrow for multi-day holds; the block CI is shown as a check and agrees.
- R conventions: wide ATR stops (2.5-3 x ATR14, roughly 6-12% of price) make R small in dollar terms; a stop-out is about -1.0R (-1.3R to -1.9R when gapped through).
- Quarter 2026Q4 is only Oct-Nov; V3/V4/V5 had a few positions closed at 2026-12-09 ('end of data': 4, 8 and 4 trades).
- Intraday and earnings-calendar angles remain partly open (other time-of-day rules, true PEAD); a longer SIP history before 2024 would help for the slow trend variants.

## Takeaway for the $1M challenge
Nothing here approaches the +0.10R bar with statistical support; the best-looking numbers (V3, V4) come from a few outlier trades and reversed in recent quarters. Short-term mean reversion (V1, V2) is about zero after 0.05%/side costs, consistent with it being well arbitraged. If follow-up is wanted: widen the ETF/stock trend universe or extend history before 2024 to get n>>150 for the trend/momentum family, which is the only one with a plausible positive-skew edge; and test true earnings-surprise drift with an earnings calendar. Do not change live rules based on this study.

## Files (all untracked, under /workspace/strategy-audit/paper-trading/practice/backtests/study4/)
- PREREGISTRATION-study4-2026-12-10.md, REPORT-study4-2026-12-10.md (this file)
- summary_study4_test.json (all stats, quarters, exits, multiplicity), trades_study4_test.csv, test_run.log, .test_ran (run-once marker)
- dev_grid_log.txt (dev configs), dev_look.py, dev_grid.py, dev_grid2.py
- Code: s4lib.py (engine, stats), variants.py (V1-V5), v6_intraday.py (V6), run_test.py, build_panel.py, fetch_warmup.py, fetch_min.py, etf_list.json
- Data: panel4.pkl (SIP daily 2023-2026), daily_sip_2023.pkl, min_iex_3etf.pkl
