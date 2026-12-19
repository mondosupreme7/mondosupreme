# ORB both-sides-break study: results (paper only, informational, not advice)

**Verdict: all 6 variants FAIL on the untouched test window (SIP).**
Simulated money only; no brokerage order, account or alert call. Swing gates and live rules unchanged. No rule change is proposed.


## Setup
- Proposal (Stock Trader): if the first bar after the opening range trades through both the OR high and the OR low, skip ORB for that
  ticker that day (VWAP still allowed). Alternative: take the side that bar closed on.
- Baseline (current engine, intraday_step.py): a bar that breaks both triggers while both sides are fresh is taken **long** (long checked first).
- Pre-registration: PREREGISTRATION-orb-both-sides-2026-12-18.md, commit acb06a4 (Dec 18, 14:54 ET), before any run. Dev lock: DEV-LOCK.md, commit 9df1483 (16:42 ET).
- Universe: all gap-candidate ticker-days (catalyst study events_all.csv, labeled and unlabeled), replayed one ticker-day at a time, all setups.
- Data source: Alpaca **SIP** 1-minute bars (verdict). Cross-check: Alpaca **IEX** 1-minute bars (dev only; IEX test not run). Robinhood minute bars are
  filler before ~2026-10-28, so Robinhood supplied no replay bars.
- Windows: dev 2024-06-03 to 2025-06-30; test 2025-07-01 to 2026-11-30, run once. Costs 0.05% per side, stressed 0.10%.
- Run notes: Dev SIP ran 14:54-16:13 ET and dev IEX 16:13-16:42 ET (resumed from per-day checkpoints after interruptions). The single SIP test run started 16:42:41 ET, after the dev lock commit 9df1483 (16:42:36 ET). It was interrupted once by a box restart at 42 of 357 day-parts and resumed at 17:13 ET from the checkpoints (same run, no finished day recomputed; logged in watchdog.log on the box). It finished 20:05 ET. Code unchanged since the pre-registration. Analysis run once.

## Test results, SIP (verdict)
| Variant | n | expR @0.05% | expR @0.10% | 95% CI low (day-clustered) | quarters + | walk-forward | neighbors | changed vs V0 | dExpR vs V0 [95% CI] | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| V0 baseline (long on both-sides bar) | 5969 | -0.118 | -0.215 | -0.179 | 0/6 | FAIL (-0.078) | FAIL | 0 | - | **FAIL** |
| V1 skip, first 1-min bar | 5969 | -0.118 | -0.216 | -0.180 | 0/6 | FAIL (-0.078) | FAIL | 1 | -0.0005 [-0.0017, +0.0000] | **FAIL** |
| V2 close-side, first 1-min bar | 5969 | -0.118 | -0.215 | -0.178 | 0/6 | FAIL (-0.077) | FAIL | 2 | -0.0003 [-0.0016, +0.0007] | **FAIL** |
| V3 skip, first break bar | 5968 | -0.118 | -0.215 | -0.178 | 0/6 | FAIL (-0.077) | FAIL | 2 | -0.0002 [-0.0016, +0.0008] | **FAIL** |
| V4 close-side, first break bar | 5968 | -0.118 | -0.215 | -0.177 | 0/6 | FAIL (-0.077) | FAIL | 3 | +0.0000 [-0.0013, +0.0012] | **FAIL** |
| V5 skip, 5-min first bar (after 9:40) | 5969 | -0.118 | -0.215 | -0.177 | 0/6 | FAIL (-0.078) | FAIL | 0 | +0.0000 [+0.0000, +0.0000] | **FAIL** |

Both-sides cases, SIP test: 15021 ticker-days simulated, 6172 with OR width OK. First 1-min bar both sides: 10 (7 with OR width OK), baseline traded ORB on 1. First break bar both sides: 17 (13 with OR width OK), baseline traded ORB on 2. First 5-min bar both sides: 229 (163 with OR width OK).

## Dev results, SIP (reported, not a gate)
| Variant | n | expR @0.05% | expR @0.10% | 95% CI low | quarters + | changed vs V0 | dExpR vs V0 [95% CI] |
|---|---|---|---|---|---|---|---|
| V0 baseline (long on both-sides bar) | 3987 | -0.089 | -0.163 | -0.225 | 1/5 | 0 | - |
| V1 skip, first 1-min bar | 3987 | -0.089 | -0.163 | -0.223 | 1/5 | 1 | +0.0001 [+0.0000, +0.0003] |
| V2 close-side, first 1-min bar | 3987 | -0.090 | -0.164 | -0.220 | 1/5 | 2 | -0.0007 [-0.0024, +0.0002] |
| V3 skip, first break bar | 3985 | -0.089 | -0.163 | -0.218 | 1/5 | 3 | +0.0005 [+0.0000, +0.0013] |
| V4 close-side, first break bar | 3985 | -0.089 | -0.164 | -0.222 | 1/5 | 4 | -0.0002 [-0.0020, +0.0011] |
| V5 skip, 5-min first bar (after 9:40) | 3987 | -0.089 | -0.163 | -0.221 | 1/5 | 0 | +0.0000 [+0.0000, +0.0000] |

Both-sides cases, SIP dev: 9554 ticker-days simulated, 4657 with OR width OK. First 1-min bar both sides: 19 (11 with OR width OK), baseline traded ORB on 1. First break bar both sides: 28 (17 with OR width OK), baseline traded ORB on 3. First 5-min bar both sides: 169 (123 with OR width OK).

## IEX cross-check (never used for the verdict)
- dev: V0 1054 / -0.076; V1 1053 / -0.074; V2 1053 / -0.074; V3 1053 / -0.074; V4 1053 / -0.074; V5 1054 / -0.076. Both-sides cases: first 1-min 4, first break 4, first 5-min 37.

## Reading
Every variant fails every check except trade count. The baseline book on this universe loses -0.118R per trade on the test window, and the clustered CI is entirely below 0.

The both-sides case is rare. On the SIP test window, the first 1-minute bar after the OR traded through both triggers on 10 of 15,021 ticker-days (7 with OR width OK), and the baseline actually took an ORB trade on only 1 of them. The first break bar was both-sided on 17 ticker-days (baseline ORB trade on 2). Each rule changed at most 3 ticker-days on the test window. The change in expectancy versus baseline is between -0.0005R and 0.0000R, and every paired CI includes 0 or is within 0.002R of it. V5 changed no ticker-day in either window: when the first 5-minute bar is both-sided, no ORB signal occurs at or after 9:40 that the rule could skip.

So the proposal cannot matter in practice: it touches too few trades to move expectancy, and the underlying setups are negative. No live rule change is supported. Day-trade entries stay paused.

## Files
obs_sim.py, obs_run.py, obs_analyze.py, summary_sip_dev.json, summary_iex_dev.json, summary_sip_both.json.
Trade-level CSVs are kept on the box (/workspace/orb-both-sides/work/results/); SHA-256 below.
SHA-256:
- cases_iex_dev.csv 160cc34e8f2bd6bb6f02d97045f227961784bdbf98ebfff61954ffd493db29a1
- cases_sip_dev.csv e662d7f5b3fb1bee0bcfb21298fc23da31cd4b362936a96548594f9d57d0643a
- cases_sip_test.csv f7e56eaae441c2eb500da68e42b4b945ac2abf930a6af2679f1473706cc1416e
- sessions_iex_dev.json 0404d3e9a4e5aa502de00434f2acf8184a1b50fa79af2b1a38dc22f58e09bdd2
- sessions_sip_dev.json ab98783e0c93c181bcbbbd61f3ef4388f1a6410e80d248e98d5b6b47d4c58e94
- sessions_sip_test.json 5a00ec998b9f8fb0f0708e8b17f441a1bc32efecb3f0ed4e9f7d5aa8f1ec07ef
- trades_iex_dev.csv 176773de4de5cd7e716866864537782de24f8425777a1777f8d7d96a20286c8b
- trades_sip_dev.csv 665cbf66d261bbb78741183eca0cc90737dc4642286926e4b11b0b68de287810
- trades_sip_test.csv be5f1bc6026daaffe285e1c93131193c35b37353a7bf9a9ab041e9418a0e6b03
