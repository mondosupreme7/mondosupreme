# Results: RSI(2) ETF pullback swing entry — FAIL (all variants, paper only, simulated money, not advice)

Run 2026-12-18 (ET). Pre-registration: `PREREG.md` (committed before any data for this study was downloaded).
The test window was run exactly once. No tuning. No live rule, gate or workflow was changed.

## Verdict
**FAIL.** None of the 4 candidate variants (V1 exact rule, V2 RSI<5, V3 RSI<15, V4 5-day cap) meets the pass bar on the test window.
Every candidate fails the same three checks: expectancy >= +0.20R, day-clustered 95% lower bound > 0, and positive at 0.10% per side.
Every candidate passes n >= 150, most quarters positive, neighbor stability, recent slice > 0, and beats its control.
The RSI(2) filter does beat "buy any eligible day" (control is negative), but the margin is small and its CI includes 0, and the
absolute edge is far below +0.2R and disappears at 0.10% per side. Nothing is proposed for live use.

## Test window: signals 2016-01-01 to 2026-11-30, Alpaca SIP daily bars (feed=sip, adjustment=all)
Data starts 2016-01-04, so the 200-day SMA is first available in Oct 2016; the first signal is 2016-10-17.

| Variant | Trades | Exp R @0.05% | Exp R @0.10% | Day-clustered 95% CI (@0.05%) | Quarters positive | Jul25–Nov26 exp R (trades) | vs control | Verdict |
|---|---|---|---|---|---|---|---|---|
| V1 RSI(2)<10, cap 10 (exact rule) | 1025 | +0.028 | -0.025 | [-0.053, +0.106] | 24/44 | +0.145 (161) | +0.049 vs C10 (diff CI [-0.024, +0.123]) | FAIL |
| V2 RSI(2)<5, cap 10 | 523 | +0.043 | -0.009 | [-0.068, +0.153] | 26/44 | +0.200 (79) | +0.064 vs C10 (diff CI [-0.043, +0.170]) | FAIL |
| V3 RSI(2)<15, cap 10 | 1460 | +0.031 | -0.021 | [-0.036, +0.098] | 24/44 | +0.054 (229) | +0.053 vs C10 (diff CI [-0.011, +0.114]) | FAIL |
| V4 RSI(2)<10, cap 5 | 1032 | +0.025 | -0.027 | [-0.053, +0.104] | 24/44 | +0.144 (165) | +0.047 vs C5 (diff CI [-0.026, +0.122]) | FAIL |
| C10 control, any eligible day, cap 10 | 13445 | -0.021 | -0.076 | [-0.038, -0.005] | 16/44 | -0.024 (1974) | — | benchmark |
| C5 control, any eligible day, cap 5 | 13533 | -0.022 | -0.076 | [-0.038, -0.005] | 17/44 | -0.024 (1994) | — | benchmark |

Failed checks per candidate (all four): exp>=0.20R, ci_lo>0, exp>0 at 0.10%.
Quarters: of 44 calendar quarters, 2016Q1–Q3 have no trades (SMA200 warm-up) and count as not positive; 41 quarters have trades.

## Dev window: signals 2005-01-01 to 2015-12-31, Yahoo Finance adjusted daily bars (reported, not a gate)
| Variant | Trades | Exp R @0.05% | Exp R @0.10% | Day-clustered 95% CI | Quarters positive | vs control |
|---|---|---|---|---|---|---|
| V1 | 1078 | +0.101 | +0.045 | [+0.018, +0.184] | 27/44 | +0.136 vs C10 |
| V2 | 500 | +0.088 | +0.033 | [-0.033, +0.206] | 27/44 | +0.123 vs C10 |
| V3 | 1588 | +0.071 | +0.015 | [+0.003, +0.140] | 27/44 | +0.106 vs C10 |
| V4 | 1086 | +0.093 | +0.037 | [+0.013, +0.172] | 27/44 | +0.128 vs C5 |
| C10 | 14411 | -0.035 | -0.091 | [-0.054, -0.016] | 10/44 | — |
| C5 | 14488 | -0.035 | -0.091 | [-0.054, -0.017] | 10/44 | — |

On dev, V1 was positive with a CI above 0 but still below +0.20R (+0.101R). The edge shrank from dev to test (+0.101R -> +0.028R),
in line with the earlier finding that the RSI(2) dip edge over the any-eligible-day control is small and decays.

## Data sources and problems
- Dev: Yahoo Finance adjusted daily bars (yfinance, auto_adjust=True), 2003-01-02 to 2016-01-29, all 10 symbols, no missing sessions.
- Test: Alpaca SIP daily bars, feed=sip, adjustment=all, 2016-01-04 to 2026-12-17, all 10 symbols, no missing sessions vs SPY.
  Bars after 2026-11-30 only close trades signalled by 2026-11-30. No trade was open at the end of data.
- Alpaca returned HTTP 403 "subscription does not permit querying recent SIP data" for an end timestamp of 2026-12-19 (future);
  fixed by ending the request at 2026-12-18 04:00 UTC. No effect on the rules.
- Alpaca SIP daily history starts 2016-01-04, so the planned 2015 warm-up did not exist. Consequence: no test signals before
  2016-10-17 (about 9.5 months of the test window have no trades). This lowers trade counts but every candidate still has > 500 trades.
- Source overlap check, Yahoo vs Alpaca SIP, 19 common sessions 2016-01-04..2016-01-29: daily returns agree closely
  (median abs difference <= 0.03%, max 0.06%). Price levels differ by a near-constant factor (about 0.3–0.8%; XLF about 19.7%,
  a split/adjustment convention difference). A constant factor does not change SMA/RSI comparisons or R multiples.

## Files
- `PREREG.md`, `study.py` (fetch + simulation + stats), `results_{dev,test}.csv`, `quarters_{dev,test}.csv`, `summary_{dev,test}.json`.
- Full trade lists (about 3.5 MB each) are not committed to keep the PR small; rerun `study.py run dev|test` to regenerate.

Decision is Director's.
