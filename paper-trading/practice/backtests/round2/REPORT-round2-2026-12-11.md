# Measurement round 2: report (Dec 11, 2026, ET)

Paper only. Not advice. Measurement only: no gate, entry rule or sizing rule was changed, and no production code was edited. Nothing here is a candidate for promotion.

## Summary
| Item | Result |
|---|---|
| Pass bar | Walk-forward and ±1-step neighbor stability are now **required** on top of the unchanged main bar (`PASS-BAR.md`, `passbar2.py`) |
| Regime breakdown | No bucket in studies 1, 2 or 4 has a day-clustered 95% CI fully above 0, except study 4 V3 in high vol (n 27, one trend-ETF variant, not pre-registered as a bucket, so treat it as noise until forward data says otherwise). SPY was below its 200-day on only 18 of 357 test sessions, so every "below 200d" bucket is thin |
| Spread proxy | The Corwin–Schultz half spread per side turns every study 1 variant from about +0.0R to **about −0.7 to −1.1R**, study 2 to about −0.2 to −0.4R, and study 4 by −0.07 to −0.85R. That is an upper-bound stress: CS reads 0.21% for SPY, whose real quoted spread is about 0.002%. See caveats |
| Mixed closes | **21,572 of 2,410,594 sessions (0.89%)** in today's swing-universe 2y series keep a Yahoo raw close inside an Alpaca adjusted series, across 730 of 5,045 symbols; 6,793 fall in the last 252 sessions. 3,352 of those sessions (20 symbols) are off the adjusted basis by more than 1% |
| Point-in-time replay | Adding the 25 delisted common stocks that traded in the 60-session window adds 1,422 name-sessions (+0.5%), but **none passes the $20M liquidity gate**, so picks, fills and R are identical (8 official, 2 filled, mean R −0.40 on both universes) |
| ETF trend prereg | Frozen in `PREREGISTRATION-etf-trend-2026-12-11.md`, with the scorer in `etf_trend.py`. The forward window runs 2026-12-14 to 2027-12-31. The only past-window run is labeled NOT EVIDENCE |

## 1. Pass bar
See `PASS-BAR.md`. evaluate.py is not modified. `passbar2.combined(main, wf, nb)` is the new verdict, and `test_passbar2.py` (synthetic) checks three cases: a real smooth edge passes, no edge fails walk-forward, and a one-point spike fails the neighbor check.

## 2. Regime breakdown (descriptive only)
Test window: Jul 1, 2025 to Nov 30, 2026, at 0.05% per side. The tags use only the prior close: SPY close vs its 200-day SMA, and SPY 20-day realized-vol terciles over the window's sessions (cuts 10.4% and 13.2% annualized). Cells show mean R [day-clustered 95% CI] (n). Source: `regime_breakdown.json`, made by `regime_spread.py`.

| Study | Variant | All | SPY > 200d | SPY < 200d | Low vol | Mid vol | High vol |
|---|---|---|---|---|---|---|---|
| study1 | V0_baseline_v1.1 | +0.039 [-0.063, +0.142] (n 640) | +0.035 [-0.068, +0.138] (n 617) | +0.171 [-0.405, +0.690] (n 23) | -0.011 [-0.191, +0.177] (n 220) | +0.053 [-0.117, +0.227] (n 205) | +0.078 [-0.089, +0.244] (n 215) |
| study1 | V1_orb_first_candle_no_cap | -0.008 [-0.117, +0.103] (n 581) | -0.011 [-0.120, +0.105] (n 562) | +0.066 [-0.482, +0.629] (n 19) | -0.016 [-0.218, +0.203] (n 204) | -0.049 [-0.226, +0.139] (n 188) | +0.042 [-0.137, +0.218] (n 189) |
| study1 | V2_min_stop_0.8pct | +0.023 [-0.081, +0.130] (n 522) | +0.015 [-0.091, +0.125] (n 505) | +0.260 [-0.262, +0.704] (n 17) | +0.024 [-0.172, +0.227] (n 180) | +0.007 [-0.161, +0.179] (n 164) | +0.038 [-0.141, +0.217] (n 178) |
| study1 | V3_no_vwap_rejection_short | +0.032 [-0.074, +0.139] (n 536) | +0.026 [-0.080, +0.134] (n 522) | +0.246 [-0.300, +0.739] (n 14) | +0.013 [-0.178, +0.208] (n 187) | +0.025 [-0.162, +0.211] (n 164) | +0.056 [-0.114, +0.229] (n 185) |
| study1 | V4_risk_1pct | +0.032 [-0.069, +0.134] (n 651) | +0.026 [-0.077, +0.132] (n 628) | +0.171 [-0.405, +0.690] (n 23) | +0.006 [-0.167, +0.188] (n 226) | +0.028 [-0.152, +0.212] (n 210) | +0.062 [-0.108, +0.231] (n 215) |
| study1 | V5_combo_V1_V2_V3 | +0.013 [-0.112, +0.143] (n 402) | +0.011 [-0.117, +0.144] (n 393) | +0.105 [-0.486, +0.685] (n 9) | +0.018 [-0.206, +0.261] (n 147) | -0.034 [-0.241, +0.195] (n 121) | +0.049 [-0.144, +0.247] (n 134) |
| study2 | G1_gap_up_fade_short | +0.014 [-0.047, +0.076] (n 17581) | +0.000 [-0.061, +0.067] (n 15093) | +0.100 [-0.145, +0.188] (n 2488) | -0.052 [-0.110, +0.005] (n 3930) | -0.026 [-0.132, +0.095] (n 5545) | +0.074 [-0.028, +0.173] (n 8106) |
| study2 | G2_gap_down_fade_long | -0.008 [-0.106, +0.092] (n 15387) | -0.046 [-0.126, +0.037] (n 14187) | +0.437 [-0.429, +0.856] (n 1200) | -0.097 [-0.220, +0.035] (n 4267) | -0.057 [-0.214, +0.090] (n 5101) | +0.096 [-0.082, +0.284] (n 6019) |
| study2 | G3_gap_continuation | -0.052 [-0.110, +0.009] (n 32968) | -0.031 [-0.086, +0.027] (n 29280) | -0.226 [-0.435, +0.106] (n 3688) | +0.028 [-0.066, +0.133] (n 8197) | +0.005 [-0.099, +0.106] (n 10646) | -0.143 [-0.227, -0.052] (n 14125) |
| study2 | G4_gap_up_fade_short_riskoff | +0.100 [-0.145, +0.188] (n 2488) | – | +0.100 [-0.145, +0.188] (n 2488) | – | -0.436 [-0.436, -0.436] (n 4) | +0.100 [-0.150, +0.190] (n 2484) |
| study2 | G5_gap_up_fade_short_riskon | +0.000 [-0.061, +0.067] (n 15093) | +0.000 [-0.061, +0.067] (n 15093) | – | -0.052 [-0.110, +0.005] (n 3930) | -0.025 [-0.131, +0.097] (n 5541) | +0.062 [-0.052, +0.193] (n 5622) |
| study2 | G6_gap_down_long_5session | +0.009 [-0.175, +0.226] (n 15387) | -0.123 [-0.234, -0.004] (n 14187) | +1.579 [-0.145, +2.374] (n 1200) | -0.184 [-0.349, +0.002] (n 4267) | -0.017 [-0.227, +0.224] (n 5101) | +0.168 [-0.233, +0.625] (n 6019) |
| study4 | V1_rsi2_stock_pullback | -0.029 [-0.076, +0.016] (n 517) | -0.042 [-0.090, +0.004] (n 484) | +0.157 [-0.036, +0.320] (n 33) | -0.082 [-0.161, -0.004] (n 170) | -0.033 [-0.104, +0.036] (n 177) | +0.027 [-0.060, +0.111] (n 170) |
| study4 | V2_etf_3day_pullback | +0.029 [-0.029, +0.086] (n 346) | +0.029 [-0.030, +0.087] (n 333) | +0.048 [-0.451, +0.428] (n 13) | +0.051 [-0.038, +0.140] (n 130) | +0.021 [-0.088, +0.125] (n 114) | +0.011 [-0.105, +0.119] (n 102) |
| study4 | V3_etf_donchian_trend | +0.380 [-0.086, +0.987] (n 94) | +0.387 [-0.085, +1.010] (n 93) | -0.260 [-0.260, -0.260] (n 1) | +1.165 [-0.060, +2.737] (n 28) | -0.339 [-0.716, +0.140] (n 39) | +0.605 [+0.199, +1.095] (n 27) |
| study4 | V4_stock_52wk_high | +0.183 [-0.090, +0.502] (n 137) | +0.200 [-0.089, +0.517] (n 132) | -0.269 [-0.730, +0.424] (n 5) | -0.009 [-0.384, +0.415] (n 47) | +0.518 [-0.084, +1.224] (n 48) | +0.015 [-0.307, +0.383] (n 42) |
| study4 | V5_event_gap_drift | -0.029 [-0.181, +0.127] (n 205) | -0.025 [-0.187, +0.138] (n 194) | -0.104 [-0.545, +0.350] (n 11) | +0.011 [-0.219, +0.255] (n 82) | -0.091 [-0.434, +0.242] (n 61) | -0.020 [-0.232, +0.216] (n 62) |
| study4 | V6_last_half_hour_momentum | -0.287 [-0.332, -0.240] (n 1058) | -0.281 [-0.326, -0.234] (n 1007) | -0.406 [-0.683, -0.108] (n 51) | -0.208 [-0.285, -0.124] (n 350) | -0.299 [-0.369, -0.228] (n 357) | -0.354 [-0.436, -0.271] (n 351) |

Highlights. These are descriptive, nothing here was chosen, and nothing should be tuned from it:
- Study 1 day-trade: flat in every bucket. Baseline is +0.035 above the 200d (n 617) and +0.17 below it (n 23, CI −0.40 to +0.69), with high vol +0.08 against low vol −0.01. All CIs span 0.
- Study 2 gaps: gap-down longs look better below the 200d (G2 +0.44, G6 +1.58), but those buckets cover 1,200 trades on only about 18 sessions, so the CIs are wide and span 0. G3 gap continuation in high vol is −0.14 [−0.23, −0.05], a CI fully below 0.
- Study 4: V6 last-half-hour momentum is negative in every bucket. V3 Donchian is +0.61 [+0.20, +1.10] in high vol (n 27) but −0.34 in mid vol, which is not a stable pattern.

## 3. Spread proxy (Corwin–Schultz)
Method: `r2lib.corwin_schultz` uses the two-day high/low estimator with the overnight adjustment, with negative pairs set to 0. Per symbol, it takes a rolling mean of 21 pairs ending the session before entry, from SIP daily bars. Each trade's R is reduced by `spread/2 × (entry + exit) / |entry − stop|`, on top of the 0.05% per side already in `r`. Coverage was 100% of trades. Source: `spread_costs.json`.

| Study | Variant | n | Median CS spread % | Median extra R | ExpR @0.05% | ExpR @0.05% + spread | Δ | CI with spread |
|---|---|---:|---:|---:|---:|---:|---:|---|
| study1 | V0_baseline_v1.1 | 640 | 0.90 | 0.732 | +0.039 | -0.963 | -1.003 | [-1.089, -0.843] |
| study1 | V1_orb_first_candle_no_cap | 581 | 0.90 | 0.837 | -0.008 | -1.106 | -1.098 | [-1.242, -0.973] |
| study1 | V2_min_stop_0.8pct | 522 | 0.92 | 0.623 | +0.023 | -0.727 | -0.751 | [-0.842, -0.611] |
| study1 | V3_no_vwap_rejection_short | 536 | 0.87 | 0.624 | +0.032 | -0.770 | -0.802 | [-0.890, -0.647] |
| study1 | V4_risk_1pct | 651 | 0.91 | 0.747 | +0.032 | -0.996 | -1.028 | [-1.124, -0.876] |
| study1 | V5_combo_V1_V2_V3 | 402 | 0.91 | 0.627 | +0.013 | -0.734 | -0.746 | [-0.874, -0.593] |
| study2 | G1_gap_up_fade_short | 17581 | 1.14 | 0.281 | +0.014 | -0.317 | -0.331 | [-0.381, -0.254] |
| study2 | G2_gap_down_fade_long | 15387 | 1.18 | 0.291 | -0.008 | -0.351 | -0.343 | [-0.450, -0.251] |
| study2 | G3_gap_continuation | 32968 | 1.16 | 0.286 | -0.052 | -0.389 | -0.337 | [-0.448, -0.328] |
| study2 | G4_gap_up_fade_short_riskoff | 2488 | 1.03 | 0.254 | +0.100 | -0.187 | -0.287 | [-0.496, -0.081] |
| study2 | G5_gap_up_fade_short_riskon | 15093 | 1.16 | 0.287 | +0.000 | -0.339 | -0.339 | [-0.398, -0.272] |
| study2 | G6_gap_down_long_5session | 15387 | 1.18 | 0.291 | +0.009 | -0.334 | -0.343 | [-0.519, -0.117] |
| study4 | V1_rsi2_stock_pullback | 517 | 0.65 | 0.079 | -0.029 | -0.110 | -0.081 | [-0.156, -0.065] |
| study4 | V2_etf_3day_pullback | 346 | 0.37 | 0.078 | +0.029 | -0.049 | -0.079 | [-0.107, +0.006] |
| study4 | V3_etf_donchian_trend | 94 | 0.39 | 0.075 | +0.380 | +0.307 | -0.073 | [-0.160, +0.915] |
| study4 | V4_stock_52wk_high | 137 | 1.17 | 0.081 | +0.183 | +0.098 | -0.085 | [-0.174, +0.416] |
| study4 | V5_event_gap_drift | 205 | 1.07 | 0.070 | -0.029 | -0.102 | -0.073 | [-0.254, +0.053] |
| study4 | V6_last_half_hour_momentum | 1058 | 0.28 | 0.804 | -0.287 | -1.135 | -0.848 | [-1.188, -1.080] |

Read this as a stress, not a realistic cost. On liquid names, CS measures intraday volatility more than spread. For Jul 2025 to Nov 2026 the CS median reads SPY 0.21%, QQQ 0.28%, AAPL 0.48% and QBTS 1.82%, while SPY's real quoted spread is about 0.002%. Tight-stop intraday streams (study 1 and study 4 V6) are hit hardest because the cost is divided by a small per-share risk. The conclusion doesn't change, because none of these variants passed before. What does change is that the stress shows these intraday stop-based streams have no room for any spread at all.

## 4. Data hygiene
### 4a. Mixed raw and adjusted closes
- Code paths:
  - `scripts/update-oversold-stocks.py` `_yahoo_bars` (lines 1915–1966, the bar loop at 1932–1939) reads Yahoo `indicators.quote.close`. That close is split-adjusted but **not dividend-adjusted**.
  - `scripts/alpaca_data.py` (line 5 docstring, and `_stock_query` line 450) requests IEX bars with `adjustment=all`, which is split **and dividend** adjusted.
  - `alpaca_data.combine_daily`, then `overlay_daily` (lines 275–297), swaps in Alpaca OHLC only on sessions where an Alpaca bar exists. Every other session keeps Yahoo's raw close.
- Measured by `mixed_close.py` on Dec 11, 2026 (ET), using the production functions over the 2y span for the 5,090-name universe:

| Measure | Count |
|---|---:|
| Universe / Yahoo OK / Yahoo failed (42 then used Alpaca price-only) | 5,090 / 5,046 / 44 |
| Series with both sources / Yahoo only (all raw) | 5,045 / 1 |
| Sessions in merged series | 2,410,594 |
| **Mixed sessions (raw Yahoo close kept)** | **21,572 (0.89%)** |
| Mixed sessions in the last 252 sessions | 6,793 |
| Symbols with at least one mixed session | 730 |
| Symbols mixed on 100 or more sessions (IEX bars sparse for thin names) | 66 |
| Mixed sessions where raw is more than 0.1% / more than 1% off the adjusted basis | 4,744 / 3,352 |
| Mixed sessions dated 2026-12-10 (last session not yet on IEX at run time) | 579 |

  The biggest gaps are dividend payers whose IEX history is sparse. IP has 497 mixed sessions, up to 9.4% off. RBNE shows a 435% gap, which looks like a split-basis mismatch.
- A second path: production `prefetch_stock_daily` stops every remaining batch on a 429. My first run got a 429, which would have left the rest of the universe on all-raw Yahoo series for that run, so the mix can also differ from run to run.
- Proposed fix (not applied): request Alpaca with `adjustment=split`, so both sources share the split-only basis and a fallback session can't create a dividend step. Or, when a series has any unmatched session, rescale the Yahoo bars by the Yahoo `adjclose/close` ratio before overlaying. Log a count of mixed sessions per run.

### 4b. Point-in-time listings (swing replay)
`pit_replay.py` runs the live `replay-swing-scan.py` `replay_sessions` twice on the same SIP daily bars with the same Nasdaq earnings calendar. The first run uses today's `scripts/universe.json` (5,062 names with bars). The second adds every inactive Nasdaq/NYSE/NYSE American common stock from `data/assets.json` that has bars in the window (25 of 887 inactive candidates).

| 60 sessions to 2026-12-03 | Today's listings | Point in time |
|---|---:|---:|
| Name-sessions analyzed | 298,572 | 299,994 |
| Passed the liquidity gate | 97,371 | 97,371 |
| Swing eligible / official / filled | 10 / 8 / 2 | 10 / 8 / 2 |
| Mean R (bootstrap 95% CI) | −0.40 (−1.00, +0.20) | same |
| Committed Yahoo replay (reference; different data source) | 7 official / 3 filled / −0.33 | |

Reading: survivorship isn't moving this replay. The delisted names Alpaca still lists were all thin (below $20M ADV), so the liquidity gate removes them before any setup check. Two limits apply here. First, Alpaca's asset list keeps only a small share of delistings (25 names with bars in 60 sessions). Second, the bars are adjustment=all SIP rather than the live Yahoo/IEX mix. So this is a lower bound on the survivorship effect, not proof that it is zero. A 250-session run (`pit_replay.py 250`, giving `pit_replay_250.json`) is included if it finished before the PR. See the PR notes.
- Proposed fix (not applied): snapshot `scripts/universe.json` by date (the git history already has it), have the replay union each session's snapshot instead of today's list, and keep a delisting file.

## 5. ETF trend pre-registration
See `PREREGISTRATION-etf-trend-2026-12-11.md` and `etf_trend.py`.

Pass test, fixed before any forward data:
- a paired circular block bootstrap with 21-session blocks, 10,000 draws and seed 20261214
- PASS only if both the 5th percentile of (Sharpe strategy − Sharpe SPY) > 0 and the 5th percentile of (MDD SPY − MDD strategy) > 0

`etf_trend_sanity_NOT_EVIDENCE.json` is a code check on Jan 2025 to Nov 2026 and **is not evidence**. It shows that the code runs: 92 rebalance trades, and costs come out at about 0.8% of equity over 23 months.

## Caveats
- Studies 1, 2 and 4 test windows have been read many times. The regime and spread re-scores reuse them descriptively and decide nothing.
- The CS spread overstates real spreads on liquid names, and a daily estimator can't see the intraday spread at entry time. Read it as an upper bound.
- The mixed-close count is a snapshot at 12:30–12:55 AM ET on Dec 11. The 2026-12-10 count (579) reflects IEX bars not yet present for thin names.
- Big files are not committed (trade CSVs, panels, per-symbol rows). Everything regenerates from the scripts, given the /workspace/dt-backtest caches.
