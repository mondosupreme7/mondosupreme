# Next-day continuation after unlabeled high-RVOL gap-ups: FAIL at dev (paper only, simulated money, not advice)

Saturday Dec 26, 2026 study (ET). Pre-registration: `PREREG.md`, committed alone first (commit faf885e, sha256 4a873e6c720e98b0af11cc4e67dc7b5935969da3d6843acafa9e73fc4fda95fb, unchanged after the run). Pipeline: `study.py dev`; `study.py test` refuses to run because dev failed. The test window (Jul 2025-Nov 2026) was **not run**. No live rule, gate or trading code changed.

## Pick
The ranked queue `hypotheses.md` had no untested entry (both entries FAIL), and no rule change was proposed this week. New theme: gap behavior, on the historical catalyst-events candidate list. The catalyst study (#242) left unlabeled gap days (about 74% of candidates) untested as a separate question.

## Cost check (dev only, before prereg)
Unlabeled gap-ups, long next-session open to close: gross **+0.725%** per trade (n=3,881), above the 0.40% bar. One-session hold, so the multi-day excess rule does not strictly apply; reported anyway: excess over SPY +0.011%, excess over same-date random stocks +0.176%. Several dev slices were viewed in that screen, so the pick is dev-selected (disclosed in PREREG.md).

## Dev results (2024-06-03..2025-06-30, Alpaca SIP daily)
R = net return / 4% stop. LB95 = day-clustered bootstrap 95% lower bound at 0.05%/side.

| Variant | Trades | Exp R @0.05% | LB95 (R) | Exp R @0.10% | Net %/trade @0.10% | Quarters + | Excess vs SPY % | Excess vs random % | Pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **V1 primary**: unlabeled gap-ups, next open to next close | 3,881 | +0.159 | -0.083 | +0.134 | +0.535 | 1/5 | -0.078 | +0.167 | **FAIL** |
| V2: V1 and gap-day close > open | 1,752 | -0.053 | -0.157 | -0.078 | -0.311 | 2/5 | -0.326 | -0.155 | FAIL |
| V3: V1 and gap >= 5% | 1,576 | +0.193 | -0.048 | +0.168 | +0.672 | 2/5 | +0.195 | +0.425 | FAIL |
| V4: V1 and SPY above 200-day | 2,310 | -0.008 | -0.134 | -0.033 | -0.133 | 1/3 | -0.174 | -0.020 | FAIL |
| V5: V1 entered at gap-day close | 3,881 | +0.174 | -0.062 | +0.149 | +0.596 | 2/5 | -0.069 | +0.160 | FAIL |
| V6: all gap-ups | 5,085 | +0.123 | -0.068 | +0.097 | +0.390 | 1/5 | -0.043 | +0.166 | FAIL |

V1 fails: expectancy +0.159R < +0.20R, LB95 -0.083 < 0, 1 of 5 quarters positive, and it trails SPY's same-session open-to-close (-0.078%). It passes only n >= 150, positive at 0.10%, and beating the random control. No variant passes; under the no-rescue rule none could rescue V1 anyway. V3 is the closest (+0.193R) but is a filter arm, below +0.20R, with LB95 below 0 and 2 of 5 quarters positive.

Concentration: V1 by quarter (R @0.05%): 2024Q2 -0.076, 2024Q3 -0.073, 2024Q4 -0.001, 2025Q1 -0.180, 2025Q2 +0.554. The positive mean comes from 2025Q2 (the April 2025 rebound). The equal-weighted daily mean net return is -0.155%.

## Test
Not run. Dev failed, per the pre-registered kill condition.

## Data and coverage
- Candidate list: catalyst-events `events_all.csv` (box copy; Alpaca SIP daily/5-minute bars for gap and RVOL; labels from the Robinhood earnings calendar and SEC EDGAR, point in time).
- Prices: Alpaca SIP daily bars, adjustment=all, box cache 2024-01-02..2026-12-09. Coverage: 3,881 of 3,881 dev unlabeled gap-ups had a next-session bar (100%).
- V4 has only 3 quarters: the cached SPY history starts 2024-01-02, so its 200-day SMA exists only from about Oct 2024.
- No minute bars and no Robinhood data were used in this run.

## MDE
Dev day-clustered MDE 1.74% per trade (0.43R). MDE IR 0.17, so not underpowered by the IR rule, but the +0.20R bar is below the dev MDE in R.

## Verdict
**FAIL at dev.** No rule change proposed.
