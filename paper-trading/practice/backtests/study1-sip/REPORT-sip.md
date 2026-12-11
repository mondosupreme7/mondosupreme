# Study 1 re-measured on SIP 1-minute bars, and the Dec 1-10 live reproduction (paper only, simulated money, informational, not advice)

Run 2026-12-11 (ET). This is a **re-measurement of study 1, not a new variant**. Nothing was tuned: same `sim.py` (unchanged copy in this folder),
same 6 pre-registered variants, same windows (dev Jun 3 2024 to Jun 30 2025, test Jul 1 2025 to Nov 30 2026), same costs (0.05% and 0.10% per side),
same day-clustered bootstrap and pass bar. Only the bars changed. Touching the test window here is a measurement look and is logged in `../HOLDOUT.md`.

## 1. Does the Alpaca plan allow SIP 1-minute bars historically?

**Yes.** A single request with `feed=sip` returned full 1-minute bars (for example 61 AAPL bars for 9:30 to 10:30 ET on 2025-03-11, and SIP had bars on
2025-03-10 when IEX returned none for AAPL at all that morning, which is a visible IEX gap). The full set was then pulled for all 633 sessions from
2024-06-03 to 2026-12-09 (premarket 5-minute bars for RVOL plus regular-session 1-minute bars for every gap/RVOL candidate and SPY), without a plan error.
Scripts: `prep_days_sip.py` (same logic as the IEX prep, `feed=sip`), `evaluate_sip.py`.

Two SIP RVOL specs were run, because IEX premarket volume is near zero but SIP premarket volume is real:
- **SIP, OR-RVOL** (same spec as the IEX study: first 5-minute volume ratio only; the cleanest apples-to-apples feed comparison).
- **SIP, engine RVOL** (max of premarket ratio and first-5-minute ratio, as the live `premarket_plan.py` computes it). Declared the primary backtest reference before looking, because it is closest to the live rule.

## 2. IEX vs SIP

Baseline v1.1 (V0), test window, 0.05% per side (full six-variant tables below):

| Feed / RVOL spec | Trades | Exp R @0.05% | Day-clustered 95% CI | Exp R @0.10% | Positive quarters |
|---|---:|---:|---|---:|---|
| IEX (study 1, coverage >= 85%) | 640 | +0.039 | [-0.062, +0.142] | -0.043 | 5/6 |
| SIP, OR-RVOL | 636 | -0.071 | [-0.159, +0.020] | -0.173 | 3/6 |
| SIP, engine RVOL | 650 | -0.056 | [-0.148, +0.039] | -0.182 | 2/6 |
| IEX, no coverage filter | 621 | +0.003 | [-0.099, +0.106] | -0.080 | |
| SIP, OR-RVOL, no coverage filter | 623 | -0.057 | [-0.144, +0.035] | -0.164 | |

**Result: the verdict does not change, and the small positive IEX number was noise.** All 6 variants still fail on SIP in the test window (and in dev), every
CI spans 0, and every variant is negative at 0.10% per side. The baseline moves from +0.039R on IEX to -0.07R / -0.06R on SIP, a shift of about 0.1R that is inside the CI width
(about 0.2R) of both runs. Trade-level overlap explains why: only 189 of the 640 IEX baseline trades are the same name, day and side as a SIP trade, because
RVOL, the 85% coverage filter and the top-8 ranking are computed on a different volume series (the IEX coverage filter dropped about 21 candidate names a day on IEX versus 3 on SIP).
Where both feeds took the same trade the R values agree (correlation 0.81, same exit reason 80%). Trades only IEX took averaged +0.004R, trades only SIP took -0.126R.
So feed choice changes which names are on the list, and the selection noise alone is bigger than the "edge" the IEX run showed.
Dev window baseline: IEX -0.059R, SIP -0.051R (OR) and -0.081R (engine); no pass.
By setup on SIP (OR-RVOL, test): ORB long -0.10R (n=81), ORB short -0.05R (n=119), VWAP reclaim long -0.03R (n=276), VWAP rejection short -0.14R (n=160). The "ORB short +0.17R" seen on IEX does not survive SIP, which supports the earlier warning that it was not a stable signal.


### test window, IEX vs SIP, OR-RVOL (same spec as IEX)

| Variant | IEX n | IEX exp R @0.05% | IEX CI | IEX exp R @0.10% | SIP n | SIP exp R @0.05% | SIP CI | SIP exp R @0.10% | SIP +qtrs | SIP pass |
|---|---:|---:|---|---:|---:|---:|---|---:|---|---|
| V0_baseline_v1.1 | 640 | +0.039 | [-0.062, +0.142] | -0.043 | 636 | -0.071 | [-0.159, +0.020] | -0.173 | 3/6 | fail |
| V1_orb_first_candle_no_cap | 581 | -0.008 | [-0.118, +0.106] | -0.104 | 601 | -0.054 | [-0.150, +0.047] | -0.179 | 3/6 | fail |
| V2_min_stop_0.8pct | 522 | +0.023 | [-0.082, +0.130] | -0.030 | 489 | -0.048 | [-0.150, +0.058] | -0.123 | 3/6 | fail |
| V3_no_vwap_rejection_short | 536 | +0.032 | [-0.073, +0.139] | -0.045 | 496 | -0.046 | [-0.146, +0.052] | -0.159 | 3/6 | fail |
| V4_risk_1pct | 651 | +0.032 | [-0.068, +0.136] | -0.060 | 645 | -0.065 | [-0.158, +0.024] | -0.174 | 3/6 | fail |
| V5_combo_V1_V2_V3 | 402 | +0.013 | [-0.112, +0.140] | -0.077 | 363 | -0.026 | [-0.150, +0.099] | -0.121 | 2/6 | fail |

### test window, IEX vs SIP, engine RVOL = max(premarket, OR)

| Variant | IEX n | IEX exp R @0.05% | IEX CI | IEX exp R @0.10% | SIP n | SIP exp R @0.05% | SIP CI | SIP exp R @0.10% | SIP +qtrs | SIP pass |
|---|---:|---:|---|---:|---:|---:|---|---:|---|---|
| V0_baseline_v1.1 | 640 | +0.039 | [-0.062, +0.142] | -0.043 | 650 | -0.056 | [-0.148, +0.039] | -0.182 | 2/6 | fail |
| V1_orb_first_candle_no_cap | 581 | -0.008 | [-0.118, +0.106] | -0.104 | 620 | -0.072 | [-0.165, +0.024] | -0.207 | 1/6 | fail |
| V2_min_stop_0.8pct | 522 | +0.023 | [-0.082, +0.130] | -0.030 | 493 | -0.090 | [-0.195, +0.018] | -0.172 | 2/6 | fail |
| V3_no_vwap_rejection_short | 536 | +0.032 | [-0.073, +0.139] | -0.045 | 497 | -0.054 | [-0.159, +0.049] | -0.172 | 2/6 | fail |
| V4_risk_1pct | 651 | +0.032 | [-0.068, +0.136] | -0.060 | 664 | -0.059 | [-0.151, +0.033] | -0.182 | 2/6 | fail |
| V5_combo_V1_V2_V3 | 402 | +0.013 | [-0.112, +0.140] | -0.077 | 372 | -0.115 | [-0.228, +0.001] | -0.219 | 1/6 | fail |

### dev window, IEX vs SIP, OR-RVOL (same spec as IEX)

| Variant | IEX n | IEX exp R @0.05% | IEX CI | IEX exp R @0.10% | SIP n | SIP exp R @0.05% | SIP CI | SIP exp R @0.10% | SIP +qtrs | SIP pass |
|---|---:|---:|---|---:|---:|---:|---|---:|---|---|
| V0_baseline_v1.1 | 433 | -0.059 | [-0.171, +0.051] | -0.156 | 504 | -0.051 | [-0.151, +0.052] | -0.095 | 2/5 | fail |
| V1_orb_first_candle_no_cap | 386 | -0.032 | [-0.167, +0.106] | -0.157 | 460 | -0.005 | [-0.124, +0.114] | -0.068 | 3/5 | fail |
| V2_min_stop_0.8pct | 354 | -0.052 | [-0.166, +0.063] | -0.102 | 393 | -0.047 | [-0.157, +0.069] | -0.087 | 2/5 | fail |
| V3_no_vwap_rejection_short | 382 | -0.020 | [-0.130, +0.096] | -0.101 | 417 | -0.092 | [-0.196, +0.018] | -0.119 | 1/5 | fail |
| V4_risk_1pct | 438 | -0.066 | [-0.174, +0.045] | -0.165 | 516 | -0.054 | [-0.153, +0.049] | -0.106 | 2/5 | fail |
| V5_combo_V1_V2_V3 | 275 | -0.039 | [-0.171, +0.102] | -0.089 | 312 | +0.010 | [-0.130, +0.157] | -0.059 | 2/5 | fail |

### dev window, IEX vs SIP, engine RVOL = max(premarket, OR)

| Variant | IEX n | IEX exp R @0.05% | IEX CI | IEX exp R @0.10% | SIP n | SIP exp R @0.05% | SIP CI | SIP exp R @0.10% | SIP +qtrs | SIP pass |
|---|---:|---:|---|---:|---:|---:|---|---:|---|---|
| V0_baseline_v1.1 | 433 | -0.059 | [-0.171, +0.051] | -0.156 | 503 | -0.081 | [-0.188, +0.025] | -0.141 | 3/5 | fail |
| V1_orb_first_candle_no_cap | 386 | -0.032 | [-0.167, +0.106] | -0.157 | 477 | -0.099 | [-0.212, +0.014] | -0.171 | 2/5 | fail |
| V2_min_stop_0.8pct | 354 | -0.052 | [-0.166, +0.063] | -0.102 | 388 | -0.069 | [-0.183, +0.043] | -0.129 | 2/5 | fail |
| V3_no_vwap_rejection_short | 382 | -0.020 | [-0.130, +0.096] | -0.101 | 415 | -0.110 | [-0.217, +0.006] | -0.146 | 1/5 | fail |
| V4_risk_1pct | 438 | -0.066 | [-0.174, +0.045] | -0.165 | 516 | -0.081 | [-0.186, +0.027] | -0.134 | 3/5 | fail |
| V5_combo_V1_V2_V3 | 275 | -0.039 | [-0.171, +0.102] | -0.089 | 310 | -0.081 | [-0.209, +0.054] | -0.149 | 3/5 | fail |


## 3. Does the Dec 1-10, 2026 live ledger reproduce in the engine?

Method (`live_repro.py`): the live book's own post-open watchlist (symbols, gap, prior close, OR RVOL, Rule 201 flag, SPY trend) is taken from `watchlist.json` in git history
(the version in force at each entry time for Dec 7-10 where two post-open runs exist), then the study-1 engine port runs baseline v1.1 at 0.05% per side, sized on the live start-of-day equity,
over three bar sources: **IEX** (study 1's feed), **SIP**, and **live-hybrid** = what the live engine actually reads (Yahoo 1-minute OHLC and volume, with Alpaca IEX OHLC overlaid on minutes that have an IEX bar; `dtlib.chart` plus `alpaca_data.overlay_trade_bars`).
Dec 2 has no watchlist file and no live trade, so it is skipped. 11 live trades over 7 sessions.

| Bar source | Sim trades | Live trades found (same day+symbol) | Same setup | Same exit reason and R within 0.06 | Exact entry and exit prices | Sim-only trades | Sum R (live -4.39) |
|---|---:|---:|---:|---:|---:|---:|---:|
| IEX | 14 | 10 | 8 | 6 | 2 | 4 | -1.24 |
| SIP | 15 | 9 | 8 | 3 | 0 | 6 | -3.25 |
| Live-hybrid (Yahoo + IEX overlay) | 13 | 10 | 9 | 8 | 5 | 3 | -4.28 |

Trade by trade (long/short, ET times, R net of 0.05% per side slippage):

| Date | Symbol | Live (setup, entry ET, entry, exit, reason, R) | IEX sim | SIP sim | Live-hybrid sim |
|---|---|---|---|---|---|
| 12-01 | CPRT S | ORB 10:06 30.2549 to 30.8354 stop -1.03 | ORB 10:05 30.3048 to 30.8354 stop -1.03 | ORB 10:06 30.2449 to 30.8354 stop -1.03 | not entered |
| 12-03 | DXCM L | VWAP reclaim 10:40 72.076 to 72.04 breakeven stop -0.04 | VWAP reclaim 10:35 71.936 to 73.8279 target 2R +2.00 | VWAP reclaim 10:35 71.986 to 71.95 breakeven stop -0.04 | VWAP reclaim 10:40 72.046 to 71.999 breakeven stop -0.05 |
| 12-03 | HRL L | VWAP reclaim 12:17 19.2096 to 19.5002 flatten +0.97 | VWAP reclaim 12:16 19.1996 to 19.4902 flatten +0.97 | VWAP reclaim 12:17 19.2096 to 19.4902 flatten +0.91 | VWAP reclaim 12:16 19.1996 to 19.4902 flatten +0.97 |
| 12-04 | DOCU S | VWAP rejection 11:01 89.955 to 90.4852 stop -1.09 | VWAP rejection 10:59 90.005 to 90.6553 stop -1.07 | VWAP rejection 11:10 90.1949 to 89.2246 target 2R +2.00 | VWAP rejection 10:59 90.005 to 90.6553 stop -1.07 |
| 12-04 | HRB L | VWAP reclaim 11:40 50.1951 to 49.8351 stop -1.07 | VWAP reclaim 11:42 50.3101 to 49.8351 stop -1.05 | VWAP reclaim 11:38 50.1851 to 49.7251 stop -1.06 | ORB 09:35 49.2646 to 49.24 breakeven stop -0.02 |
| 12-07 | COLD S | ORB 9:40 16.3218 to 15.998 flatten +1.42 | ORB 09:40 16.3218 to 15.998 flatten +1.42 | not entered | ORB 09:40 16.3218 to 15.998 flatten +1.42 |
| 12-07 | TDS S | ORB 9:41 35.907 to 34.7874 flatten +1.49 | not entered | not entered | ORB 09:41 36.1219 to 36.14 breakeven stop -0.03 |
| 12-08 | AGCO S | VWAP rejection 10:30 98.2309 to 98.7694 stop -1.80 | ORB 10:09 97.941 to 98.7694 stop -1.19 | VWAP rejection 10:30 98.2309 to 98.6093 stop -1.15 | VWAP rejection 10:30 98.2309 to 98.7694 stop -1.80 |
| 12-09 | NAVN S | VWAP rejection 11:16 33.8631 to 34.1471 stop -1.06 | VWAP rejection 11:30 34.063 to 34.087 breakeven stop -0.18 | VWAP rejection 11:55 34.003 to 34.02 breakeven stop -0.11 | VWAP rejection 11:16 33.8631 to 34.1471 stop -1.06 |
| 12-09 | SAIL S | VWAP rejection 12:21 24.2529 to 24.4222 stop -1.08 | ORB 10:23 24.2379 to 24.25 breakeven stop -0.03 | ORB 10:24 24.1879 to 24.2 breakeven stop -0.03 | VWAP rejection 12:21 24.2529 to 24.4222 stop -1.08 |
| 12-10 | ADBE S | VWAP rejection 11:25 201.6741 to 202.8314 stop -1.10 | VWAP rejection 11:25 201.6741 to 202.8314 stop -1.10 | VWAP rejection 11:40 201.7891 to 199.7272 target 2R +2.00 | VWAP rejection 11:25 201.6741 to 202.8314 stop -1.10 |

Sim-only entries (the sim took a trade the live book did not):
- iex: 12-03 IBIT ORB 09:35 stop -1.03; 12-04 S VWAP reclaim 11:40 target 2R +2.00; 12-07 BBWI VWAP rejection 12:00 stop -1.43; 12-09 MOD VWAP rejection 11:37 flatten +0.47
- sip: 12-03 IBIT ORB 09:35 stop -1.03; 12-04 TTAN VWAP rejection 13:17 stop -1.08; 12-07 BBWI VWAP rejection 12:00 stop -1.11; 12-07 NVDA VWAP rejection 13:59 stop -1.16; 12-08 TOL VWAP rejection 11:47 breakeven stop -0.10; 12-09 MOD VWAP rejection 11:37 breakeven stop -0.27
- hybrid: 12-03 IBIT ORB 09:35 stop -1.03; 12-04 S VWAP reclaim 11:40 target 2R +2.00; 12-07 BBWI VWAP rejection 12:00 stop -1.43

**Findings and causes of mismatch**
1. **The engine logic reproduces the live book when it is given the live book's data.** On live-hybrid bars 8 of 11 trades match exit reason and R (5 to the cent: COLD, AGCO -1.80R, NAVN, SAIL, ADBE), and total R is -4.28 vs the ledger's -4.39. The rules code is not the problem.
2. **The bar feed is.** On IEX only 2 trades match to the cent and DXCM flips from a -0.04R breakeven to a +2R target; on SIP none match and DOCU and ADBE flip from -1.1R stops to +2R targets. Consolidated SIP prints and IEX-only prints give different 1-minute highs, lows and VWAP, which moves the entry minute by 1-5 minutes and then the stop/target path. This is the same effect that moved the baseline by about 0.1R in the full backtest, here visible trade by trade. Study 1's IEX and the SIP numbers are both therefore proxies for a live feed that is a third thing.
3. **TDS (Dec 7) not reproduced on live-hybrid.** The opening range matches the live one exactly (36.22 to 36.645), but the live fill was 35.907 (the 9:41 bar gapped down through the sell-stop), while re-fetched Yahoo/IEX history shows that bar opening at 36.14 and the sim fills 36.12. Bars fetched in real time are not the same as the same bars re-fetched later, and the live-time bars are not archived. Unresolved without archived live bars.
4. **CPRT (Dec 1) not entered on live-hybrid.** On IEX and SIP it reproduces to the minute (-1.03R). The hybrid run blocked one short at the own-VWAP/Rule 201 checks (blocked-signal counts are in `live_repro.json`; the symbol is not attributed), most likely from Yahoo-volume VWAP. Cause not attributed.
5. **Watchlist membership drift.** Dec 1, 3 and 4 only have a post-open watchlist written after the entries (20:07, 15:58 and 14:16 ET), so the list in force at 9:35 is not known. The sim-only IBIT (Dec 3), S and HRB-ORB (Dec 4) entries are probably names that were not yet on the live list. Dec 10's live blocked list also carries BIRK, which is not in the final plan table. Dec 7-10 use the right per-run list.
6. **Cascade effects.** BBWI (Dec 7) is a sim-only entry because the sim's TDS trade closed early, freeing a slot; live held COLD and TDS to 3:55 PM so max-open (2) blocked BBWI. One mismatch spawns the next.
7. **Sizing.** Live risk is 2% of live equity with 4x buying power; the sim sizes on live start-of-day equity at the same 2% and 4x. R is unaffected, dollar P&L is not compared.
8. **Not archived:** live-time minute bars, the live blocked-signal log (only Dec 10 is in the ledger) and the per-run watchlists on Dec 1, 3, 4. Recommendation: archive the 1-minute bars the engine used (OHLC plus volume) at each run, so reproduction is exact rather than best effort.

Caveats: 11 trades is not a sample. This shows the harness can reproduce the live book on the live feed and that the backtest feed choice matters, not that the strategy works or fails.

## 4. Files

`prep_days_sip.py`, `evaluate_sip.py`, `compare_iex_sip.py`, `live_repro.py`, `sim.py` (unchanged from study 1), `alp.py` (data helper; keys are read from an env file and never printed or stored),
`summary_*.json`, `comparison_tables.md`, `live_repro.json`, `watchlists_by_run.json`. Trade CSVs are not committed (size). `sim.py` imports `dtlib` from the pre-0.5%-sizing copy of the engine library (`engine_ref/`), which is not copied here; the live copy is `stocks/day-trade/engine/scripts/dtlib.py`.
