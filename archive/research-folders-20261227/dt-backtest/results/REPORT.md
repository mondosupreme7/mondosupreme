# Day-trade engine backtest: results (paper only, informational, not advice, no profitability claim)
Run Dec 9, 2026 (ET). Pre-registration: PREREGISTRATION.md (written 11:40 PM ET before the test window ran; test run once per spec).
Data: Alpaca SIP daily (universe, ADV, gap) + IEX 1-minute bars (intraday, RVOL IEX/IEX). Rules v1.1 frozen from the engine's dtlib.R. No orders placed.

## Verdict
**No edge. All 6 pre-registered variants FAIL the bar** in the test window (Jul 1, 2025 to Nov 30, 2026, 357 sessions). Every expectancy is within about +/-0.06R of zero at 0.05% per side, every CI spans 0, and every variant is negative at 0.10% per side. Same verdict in the no-coverage-filter sensitivity and in the dev window.

## Test window, primary spec (IEX coverage >= 85%)
| Variant | n | Win % | Avg win R | Avg loss R | Exp R @0.05% | Day-clustered 95% CI | Exp R @0.10% | Quarters (exp R @0.05%) | Pass |
|---|---:|---:|---:|---:|---:|---|---:|---|---|
| V0_baseline_v1.1 | 640 | 34.1 | +1.60 | -0.89 | **+0.039** | [-0.062, +0.142] | -0.043 | 25Q3 +0.09 (127), 25Q4 -0.06 (123), 26Q1 +0.03 (105), 26Q2 +0.01 (118), 26Q3 +0.09 (117), 26Q4 +0.14 (50) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10% |
| V1_orb_first_candle_no_cap | 581 | 31.0 | +1.70 | -0.88 | **-0.008** | [-0.118, +0.106] | -0.104 | 25Q3 +0.04 (119), 25Q4 -0.11 (105), 26Q1 -0.01 (95), 26Q2 -0.01 (111), 26Q3 +0.06 (108), 26Q4 -0.04 (43) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 2/6 (most) |
| V2_min_stop_0.8pct | 522 | 34.5 | +1.49 | -0.90 | **+0.023** | [-0.082, +0.130] | -0.030 | 25Q3 +0.10 (102), 25Q4 -0.11 (107), 26Q1 -0.02 (79), 26Q2 -0.03 (103), 26Q3 +0.10 (92), 26Q4 +0.25 (39) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 3/6 (most) |
| V3_no_vwap_rejection_short | 536 | 34.5 | +1.52 | -0.90 | **+0.032** | [-0.073, +0.139] | -0.045 | 25Q3 +0.14 (112), 25Q4 -0.09 (103), 26Q1 +0.02 (77), 26Q2 -0.06 (108), 26Q3 +0.08 (98), 26Q4 +0.19 (38) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10% |
| V4_risk_1pct | 651 | 34.1 | +1.59 | -0.90 | **+0.032** | [-0.068, +0.136] | -0.060 | 25Q3 +0.08 (129), 25Q4 -0.05 (124), 26Q1 +0.08 (107), 26Q2 -0.03 (121), 26Q3 +0.03 (120), 26Q4 +0.14 (50) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10% |
| V5_combo_V1_V2_V3 | 402 | 33.3 | +1.50 | -0.89 | **+0.013** | [-0.112, +0.140] | -0.077 | 25Q3 +0.17 (81), 25Q4 -0.13 (74), 26Q1 -0.07 (55), 26Q2 -0.10 (91), 26Q3 +0.14 (76), 26Q4 +0.13 (25) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 3/6 (most) |

## Sensitivity: no coverage filter (reported only; not used to choose)
| Variant | n | Win % | Avg win R | Avg loss R | Exp R @0.05% | Day-clustered 95% CI | Exp R @0.10% | Quarters (exp R @0.05%) | Pass |
|---|---:|---:|---:|---:|---:|---|---:|---|---|
| V0_baseline_v1.1 | 621 | 34.0 | +1.64 | -0.92 | **+0.003** | [-0.099, +0.106] | -0.080 | 25Q3 +0.10 (127), 25Q4 +0.00 (116), 26Q1 +0.10 (95), 26Q2 +0.07 (123), 26Q3 -0.14 (110), 26Q4 -0.25 (50) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10% |
| V1_orb_first_candle_no_cap | 561 | 33.3 | +1.77 | -0.92 | **+0.031** | [-0.081, +0.150] | -0.088 | 25Q3 +0.05 (121), 25Q4 +0.08 (106), 26Q1 +0.24 (87), 26Q2 -0.01 (108), 26Q3 -0.04 (98), 26Q4 -0.33 (41) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 3/6 (most) |
| V2_min_stop_0.8pct | 512 | 34.8 | +1.55 | -0.90 | **+0.016** | [-0.091, +0.126] | -0.042 | 25Q3 +0.02 (103), 25Q4 +0.09 (105), 26Q1 +0.12 (73), 26Q2 +0.01 (103), 26Q3 -0.08 (92), 26Q4 -0.14 (36) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10% |
| V3_no_vwap_rejection_short | 527 | 34.3 | +1.57 | -0.92 | **-0.003** | [-0.111, +0.107] | -0.070 | 25Q3 +0.13 (112), 25Q4 +0.03 (98), 26Q1 -0.07 (73), 26Q2 +0.03 (110), 26Q3 -0.11 (97), 26Q4 -0.15 (37) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 3/6 (most) |
| V4_risk_1pct | 633 | 33.6 | +1.63 | -0.93 | **-0.016** | [-0.121, +0.091] | -0.107 | 25Q3 +0.09 (127), 25Q4 -0.00 (120), 26Q1 +0.14 (95), 26Q2 -0.02 (127), 26Q3 -0.18 (113), 26Q4 -0.23 (51) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 2/6 (most) |
| V5_combo_V1_V2_V3 | 383 | 34.5 | +1.65 | -0.90 | **+0.057** | [-0.074, +0.194] | -0.034 | 25Q3 +0.06 (80), 25Q4 +0.12 (77), 26Q1 +0.09 (52), 26Q2 -0.06 (81), 26Q3 +0.11 (70), 26Q4 +0.04 (23) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10% |

## Dev window (Jun 3, 2024 to Jun 30, 2025; harness debugging only)
| Variant | n | Win % | Avg win R | Avg loss R | Exp R @0.05% | Day-clustered 95% CI | Exp R @0.10% | Quarters (exp R @0.05%) | Pass |
|---|---:|---:|---:|---:|---:|---|---:|---|---|
| V0_baseline_v1.1 | 433 | 32.6 | +1.43 | -0.92 | **-0.059** | [-0.171, +0.051] | -0.156 | 24Q2 -0.16 (23), 24Q3 -0.00 (75), 24Q4 -0.05 (111), 25Q1 -0.08 (86), 25Q2 -0.07 (138) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 0/5 (most) |
| V1_orb_first_candle_no_cap | 386 | 32.1 | +1.57 | -0.91 | **-0.032** | [-0.167, +0.106] | -0.157 | 24Q2 +0.04 (21), 24Q3 -0.10 (69), 24Q4 -0.06 (95), 25Q1 -0.10 (81), 25Q2 +0.06 (120) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 2/5 (most) |
| V2_min_stop_0.8pct | 354 | 33.1 | +1.34 | -0.90 | **-0.052** | [-0.166, +0.063] | -0.102 | 24Q2 -0.22 (19), 24Q3 -0.04 (63), 24Q4 -0.06 (89), 25Q1 -0.05 (67), 25Q2 -0.03 (116) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 0/5 (most) |
| V3_no_vwap_rejection_short | 382 | 34.3 | +1.40 | -0.91 | **-0.020** | [-0.130, +0.096] | -0.101 | 24Q2 -0.26 (22), 24Q3 -0.01 (70), 24Q4 -0.00 (101), 25Q1 +0.04 (69), 25Q2 -0.03 (120) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 1/5 (most) |
| V4_risk_1pct | 438 | 32.2 | +1.44 | -0.92 | **-0.066** | [-0.174, +0.045] | -0.165 | 24Q2 -0.16 (23), 24Q3 +0.01 (77), 24Q4 -0.07 (112), 25Q1 -0.09 (87), 25Q2 -0.07 (139) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 1/5 (most) |
| V5_combo_V1_V2_V3 | 275 | 33.5 | +1.34 | -0.87 | **-0.039** | [-0.171, +0.102] | -0.089 | 24Q2 +0.01 (17), 24Q3 -0.09 (53), 24Q4 -0.14 (71), 25Q1 -0.08 (51), 25Q2 +0.09 (83) | FAIL: expR>=+0.20 @0.05%; CI low>0 @0.05%; expR>0 @0.10%; positive quarters 2/5 (most) |

## Notes
- Baseline by setup, test primary: ORB long n=137 -0.041R; ORB short n=180 +0.174R; VWAP reclaim long n=203 +0.009R; VWAP rejection short n=120 -0.019R. Dev: ORB long n=105 +0.069R; ORB short n=125 -0.061R; VWAP reclaim long n=144 -0.013R; VWAP rejection short n=59 -0.397R. Sub-groups were not pre-registered; ORB short is +0.17R in test but -0.06R in dev, and VWAP rejection short is -0.02R in test but -0.40R in dev, so neither is a stable signal.
- Signal-bar settlement (the shadow-log bug fixed in PR 192): the harness never checks a position against the bar it entered on or the signal bar before it; stops are checked from the next 1-minute bar on (0 same-minute exits in 4,497 dev trades). Same as intraday_step.py.
- Validation against the live ledger, Dec 1-9, 2026 (outside both windows): CPRT short ORB 10:05 -1.03R (live 10:06, -1.03R); HRL long VWAP reclaim flatten +0.97R (live +0.97R); DOCU short VWAP rejection -1.07R (live -1.09R, no-coverage spec). Others differ (DXCM hit 2R in the sim vs a breakeven stop live; COLD/TDS/AGCO not reproduced because the gap or the IEX coverage differ).
- Deviations from live: premarket RVOL dropped (IEX premarket volume is near zero); universe = every liquid symbol rather than Yahoo's screeners plus core list; the 85% coverage filter dropped 7371 RVOL-qualified name-days in test (TDS and AGCO, traded live, had about 36% IEX coverage); sizing on a fixed $1,000 per day; no borrow or PDT checks; IEX prints only, so stops, VWAP and opening ranges use IEX trades, not consolidated.
- Multiple testing: 6 variants x 2 specs; even one pass at 95% would have been weak evidence. There was none.
- Files: trades_*.csv (every simulated trade), blocked_*.csv, days_*.csv, summary_*.json, scripts/ (alp.py, fetch_daily.py, prep_days.py, sim.py, evaluate.py), engine_ref/ (the engine files read).
