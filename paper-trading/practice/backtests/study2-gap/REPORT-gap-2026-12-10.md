# Study 2: opening-gap fade vs continuation + SPY-200d regime (paper only, informational, not advice, no profitability claim)
Pre-registration: ../PREREGISTRATION-gap-2026-12-10.md (sha256 85668736...), written before any run. Code: gap_sim.py (sha256 b2bea97e...). Test window run once (marker .gap_test_ran in /workspace/gap-study/results); a second call was refused.
Data: Alpaca SIP daily bars (consolidated). Entry at the official open, exit at the close or a 4% stop. R = net P&L / planned risk (|entry fill - stop|).

## Verdict: no edge. All 6 variants FAIL the test-window bar.
| Variant | n | Exp R @0.05% | Day-clustered 95% CI | Exp R @0.10% | Positive quarters | Pass |
|---|---:|---:|---|---:|---|---|
| G1 gap-up fade short | 17581 | +0.014 | [-0.047, +0.075] | -0.010 | 3/6 | FAIL |
| G2 gap-down fade long | 15387 | -0.008 | [-0.103, +0.093] | -0.032 | 2/6 | FAIL |
| G3 gap continuation (both) | 32968 | -0.052 | [-0.110, +0.009] | -0.076 | 0/6 | FAIL |
| G4 gap-up fade short, SPY<200d | 2488 | +0.100 | [-0.173, +0.191] | +0.074 | 2/6 (3 quarters had no trades) | FAIL |
| G5 gap-up fade short, SPY>=200d | 15093 | +0.000 | [-0.061, +0.064] | -0.024 | 2/6 | FAIL |
| G6 gap-down long, 5 sessions | 15387 | +0.009 | [-0.174, +0.226] | -0.015 | 3/6 | FAIL |

Dev window (sanity only): G1 +0.142R CI [-0.031,+0.383] 4/5; G2 +0.028; G3 -0.086; G4 +0.350R CI [-0.097,+0.886] 1/5 (42 trade days); G5 +0.023; G6 +0.036.
Caveats: no daily/position caps (hundreds of correlated names on big gap days, so day-clustering widens the CIs); daily-bar stops cannot see intraday order; SIP official open assumed fillable; no borrow fees/Rule 201 for shorts; 12 variants have now been tried on this test window across two studies.
