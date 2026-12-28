# VWAP-rejection shorts: drop them, or gate them on SPY (paper only, informational, not advice)
Run Dec 12, 2026 (ET). Pre-registration: `PREREGISTRATION-vwap-rejection-2026-12-12.md` (committed before any result was read). Simulated money only; no orders; Robinhood used read-only for the data probe only.

## Verdict
**No variant passes. Neither dropping VWAP-rejection shorts nor the SPY-below-VWAP gate shows a reliable gain, and the baseline book itself still fails the bar.** There is no evidence for a live rule change either way. The 0-for-5 (-6.13R) week is consistent with a roughly zero-edge setup, not proof that it is broken.

Primary spec: Alpaca IEX 1-minute, coverage >= 85%, test Jul 1, 2025 to Nov 30, 2026 (357 sessions), cost 0.05% per side. Full book per variant.

| Variant | Trades | Mean R | Day-clustered 95% CI | Mean R @0.10% | Quarters + | Verdict (failed checks) |
|---|---:|---:|---|---:|---|---|
| V0 baseline | 640 | +0.039 | -0.062 to +0.140 | -0.043 | 5/6 | FAIL: mean R < +0.20; CI low < 0; negative @0.10% |
| V1 (a) drop VWAP-rej shorts | 536 | +0.032 | -0.073 to +0.142 | -0.045 | 4/6 | FAIL: same three |
| V2 (b) SPY below VWAP >= 20 min | 614 | +0.026 | -0.075 to +0.128 | -0.049 | 4/6 | FAIL: same three |
| V3 (b) SPY below VWAP >= 30 min | 607 | +0.023 | -0.076 to +0.124 | -0.051 | 4/6 | FAIL: same three |
| V4 (b) SPY below VWAP >= 40 min | 602 | +0.019 | -0.084 to +0.123 | -0.052 | 4/6 | FAIL: same three |

Extra bar items: **walk-forward (b family, grid 20/30/40, 6-month train / 3-month OOS, 8 segments Dec 2024-Nov 2026): pooled OOS 845 trades, mean R -0.015, CI -0.100 to +0.070, 3/8 segments positive: FAIL.** Neighbor stability passes only trivially (V3 center +0.023R, V2 +0.026, V4 +0.019, all >= 50 trades), because the book differs by one setup; it cannot rescue a book that fails the main bar. (a) has no tunable parameter, so walk-forward is undefined for it; its four sequential test folds are +0.093, -0.057, -0.017, +0.126 R (n 156/132/149/99), against baseline +0.089, -0.076, +0.031, +0.137.

## What the VWAP-rejection shorts did on their own (primary spec, 0.05% / 0.10%)
| Variant | Window | VWAP-rej trades | Mean R @0.05% | CI (day-clustered) | Mean R @0.10% | Rest of book (ORB + reclaim) mean R |
|---|---|---:|---:|---|---:|---:|
| V0 | dev (Jun 2024-Jun 2025) | 59 | -0.397 | -0.692 to -0.083 | -0.582 | -0.006 (n 374) |
| V0 | **test** | 120 | **-0.019** | -0.271 to +0.239 | -0.114 | +0.053 (n 520) |
| V3 (SPY >= 30 min) | dev | 34 | -0.247 | -0.672 to +0.217 | -0.456 | -0.012 |
| V3 | test | 79 | -0.115 | -0.417 to +0.196 | -0.177 | +0.044 (n 528) |
Test, by setup and side, baseline: ORB long -0.041R (137), **ORB short +0.174R (180)**, VWAP reclaim long +0.009R (203), VWAP rejection short -0.019R (120). The ORB-short strength matches the live week, but ORB short was -0.061R in dev, so it is not established either.

## Does dropping or gating beat baseline? (paired, per-session total R, variant minus V0, 0.05%)
| Variant | Dev window | Test window |
|---|---|---|
| V1 drop | +18.1R (CI -0.4 to +36.0) | **-8.3R** (CI -42.1 to +23.6) |
| V2 (20 min) | +8.0R (-3.0 to +18.5) | -9.4R (-30.9 to +10.4) |
| V3 (30 min) | +12.8R (+0.5 to +26.0) | -11.3R (-34.7 to +9.9) |
| V4 (40 min) | +11.4R (+0.1 to +22.7) | -13.7R (-38.6 to +9.4) |
The sign flips between windows and every test interval spans 0. In the test window the VWAP-rejection trades the 30-minute gate removes were, roughly, net **positive** (120 baseline trades sum -2.3R; the 79 kept sum -9.1R), the opposite of what the proposal needs. Informational only.

## Sensitivities (reported, not used to choose)
Book mean R @0.05% / VWAP-rej mean R (n), test window. All fail the bar in every spec.
| Spec | V0 | V1 drop | V3 (30 min) | Notes |
|---|---|---|---|---|
| IEX, no coverage filter | +0.003 (621) / -0.018 (107) | -0.003 (527) | +0.007 (590) / -0.009 (73) | dev: drop +11.2R, gate +2.6R; test drop -3.6R, gate +2.2R |
| SIP 1-minute, cov >= 85% | -0.071 (636) / **-0.135 (160)** | -0.046 (496) | -0.061 (592) / -0.120 (111) | dev VWAP-rej was **+0.149R (105)**; test drop +22.1R (CI -8.8 to +52.7), gate +9.1R |
The setup's sign flips with the data feed and window (IEX test -0.02R, SIP test -0.14R, SIP dev +0.15R), which is the usual signature of noise. Dropping looks better in IEX dev (+18R) and SIP test (+22R) and worse in IEX test (-8R); every interval spans 0, and SIP is not the bar source the live engine uses.

Descriptive only, Dec 1-9, 2026 (outside both windows, 7 sessions, IEX): the simulator took 6 VWAP-rejection shorts for -4.26R (RKT, GTLB, BBWI, ASST, NAVN, MOD). With the 30-minute SPY gate the simulator took 3 VWAP-rejection shorts (GTLB, BBWI, NAVN) for -3.68R and the book was -4.11R vs -2.55R baseline, so the gate would not have helped that week; dropping them would have been -0.43R. Too small to mean anything.

## Reading
1. Baseline reproduces Study 1 exactly (640 trades +0.039R; drop-VWAP-rej 536 trades +0.032R), so the harness is intact.
2. The data does not support removing the setup or adding the SPY-persistence gate. Dev says "drop it" (VWAP-rej -0.40R, n=59), test says "keep it" (-0.02R, n=120). With 59 to 120 trades and a per-trade spread near 1R, a +/-0.1R effect is unresolvable; roughly 1,000 trades would be needed to detect a 0.1R edge.
3. What to do with the live week: nothing rule-wise. A cheaper, defensible control is to keep logging VWAP-rejection shorts separately and re-score after about 100 live trades (shadow only; no rule change). Only the owner can approve live rule changes, via Director.

## Data sources by date
- **Robinhood (`get_equity_historicals`, read-only)** was probed first and **covered nothing used here.** Real 1-minute bars start about Oct 28-30, 2026 (SPY real on Oct 30, Nov 2, Nov 16; flat `interpolated` filler at 705.37 / volume 0 on Oct 27 and every earlier date tried: Oct 22, Oct 15, Oct 1, Aug 3, Jun 1 2026, Jul 1 2025, Jun 3 2024; 5-minute bars for Jun 2025 are also filler). That is about 6 weeks, about 23 test sessions, none of dev. The connector also cuts each reply at 20,000 bytes (about 50 minute bars), so one symbol-session is about 8 calls; even the 23 sessions x about 15 candidates would be about 2,800 calls (limit was about 150). `rh_cache.py` is a small loader/writer for the gzip cache (`/workspace/rh-cache/<SYM>/<date>.json.gz`) that drops filler bars and returns None when a day is absent, so a later study can use Robinhood where it exists and fall back; no cache data is committed.
- **Alpaca IEX 1-minute regular-session bars** (Alpaca SIP daily bars for universe, ADV, gap, Rule 201): Jun 3, 2024 to Nov 30, 2026 for all primary results (dev Jun 3, 2024-Jun 30, 2025; test Jul 1, 2025-Nov 30, 2026). Dec 1-9, 2026 also IEX (descriptive). Dec 10-11 are not in the local cache.
- **Alpaca SIP 1-minute** for the sensitivity spec, same dates.

## Caveats
Study 1 had already run V0 and V1 on this test window (disclosed in the pre-registration), so the test is fresh only for V2-V4. No sizing, borrow or PDT modeling beyond what the engine port has; IEX prints only. Five variants x three data specs: multiple-testing applies. The stored live-rule `LIVE_MEAN_R_CI_LOW` is unchanged.

## Files
`vwap_rej_run.py`, `vwap_rej_analyze.py`, `rh_cache.py`, `summary_{iex_cov85,iex_cov0,sip_cov85}.json` (every table above), and a one-line change in `study1-sip/sim.py` (optional `spy_below_min` gate, off by default; V0 and V1 numbers are unchanged from Study 1). Trade-level CSVs are in `/workspace/vwap-rej-work/results/` on the box (about 4 MB; not committed).
