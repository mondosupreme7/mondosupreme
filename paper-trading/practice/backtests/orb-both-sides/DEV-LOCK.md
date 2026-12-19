# Dev results lock: ORB both-sides-break study (paper only, not advice)

Locked Dec 18, 2026 ~16:45 ET, **before the test window (2025-07-01 to 2026-11-30) was run.** No test-window trade has been simulated
(no test marker, no test parts). Simulated money only; no brokerage order, account or alert call. Swing gates and live rules unchanged.

## Timeline (box clock, ET)
- 14:54:26 commit acb06a4: pre-registration and code (PREREGISTRATION-orb-both-sides-2026-12-18.md, obs_sim.py, obs_run.py, obs_analyze.py).
- 14:54:31 dev SIP run started. Dev SIP finished 16:13; dev IEX finished 16:42 (resumed twice from per-day checkpoints after interruptions; no finished day rerun).
- Code unchanged since acb06a4.

## Data source
Verdict source: Alpaca **SIP** 1-minute bars. Cross-check: Alpaca **IEX** 1-minute bars. Robinhood minute bars are filler before ~2026-10-28, so not used.
SIP dev: 269 sessions, 10,224 candidate ticker-days, 9,554 simulated, 670 skipped (coverage < 85% or missing).
IEX dev: 2,789 simulated, 7,435 skipped.

## Dev results, SIP (not a gate), 2R target, all setups
| Variant | n | expR @0.05% | expR @0.10% | 95% CI (day-clustered) | quarters + | ticker-days changed vs V0 | dExpR vs V0 [95% CI] |
|---|---|---|---|---|---|---|---|
| V0 baseline | 3987 | -0.089 | -0.163 | [-0.225, 0.064] | 1/5 | 0 | - |
| V1 skip, first 1-min bar | 3987 | -0.089 | -0.163 | [-0.223, 0.067] | 1/5 | 1 | +0.0001 [0.0000, +0.0003] |
| V2 close-side, first 1-min bar | 3987 | -0.090 | -0.164 | [-0.220, 0.062] | 1/5 | 2 | -0.0007 [-0.0024, +0.0002] |
| V3 skip, first break bar | 3985 | -0.089 | -0.163 | [-0.218, 0.063] | 1/5 | 3 | +0.0005 [0.0000, +0.0013] |
| V4 close-side, first break bar | 3985 | -0.089 | -0.164 | [-0.222, 0.066] | 1/5 | 4 | -0.0002 [-0.0020, +0.0011] |
| V5 skip, 5-min first bar after 9:40 | 3987 | -0.089 | -0.163 | [-0.221, 0.065] | 1/5 | 0 | 0.0000 [0.0000, 0.0000] |

Both-sides cases, SIP dev: 9,554 ticker-days simulated, 4,657 with OR width OK.
First 1-min bar both sides: 19 (11 with OR width OK); baseline traded ORB on 1 of them.
First break bar both sides: 28 (17 with OR width OK); baseline traded ORB on 3.
First 5-min bar both sides: 169 (123 with OR width OK).

IEX dev (cross-check): V0 1054 / -0.076; V1-V4 1053 / -0.074 (2 ticker-days changed each); V5 1054 / -0.076 (0 changed).
Both-sides cases IEX dev: first 1-min 4, first break 4, first 5-min 37.

No variant meets the bar on dev (expectancy about -0.09R, far from +0.20R). The both-sides rules change at most 4 ticker-days on dev.
The test window runs once, unchanged.

## SHA-256
- trades_sip_dev.csv 665cbf66d261bbb78741183eca0cc90737dc4642286926e4b11b0b68de287810
- trades_iex_dev.csv 176773de4de5cd7e716866864537782de24f8425777a1777f8d7d96a20286c8b
- cases_sip_dev.csv e662d7f5b3fb1bee0bcfb21298fc23da31cd4b362936a96548594f9d57d0643a
- cases_iex_dev.csv 160cc34e8f2bd6bb6f02d97045f227961784bdbf98ebfff61954ffd493db29a1
- sessions_sip_dev.json ab98783e0c93c181bcbbbd61f3ef4388f1a6410e80d248e98d5b6b47d4c58e94
- sessions_iex_dev.json 0404d3e9a4e5aa502de00434f2acf8184a1b50fa79af2b1a38dc22f58e09bdd2
- summary_sip_dev.json d6813a96566d2d3f04d665f50c7c5ae45d6e9dc8c4c4b89852af4f772c316122
- summary_iex_dev.json 1f1deb149aca4660ae661b30a799fc86b6ec8ffe36e9152f0dee7a550c143b75
