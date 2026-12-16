# Dev results lock: catalyst event study (paper only, not advice)

Locked 2026-12-16 ~09:50 ET, **before the test window (2025-07-01 to 2026-11-30) was run.** No test-window trade has been simulated.
Simulated money only; no brokerage order, account or alert call. Swing gates and live rules unchanged.

## Timeline (box clock, ET)
- 08:07:57 PREREGISTRATION text written. 08:59:48 commit ac12fb5 (method, pre-registration, code).
- 09:01:02 events.csv rebuilt after the EDGAR text pull finished (labels only; the variant list and rules did not change).
- 09:01:26 commit 9f18efc: frozen events.csv (sha256 02f32c05...a7f215) + events_summary.json.
- 09:01:39 dev run started (first result file 09:01:50). No result existed before 9f18efc.
- cat_run.py: the only change since 9f18efc is per-day checkpointing so an interrupted run resumes (no logic change).

## Data source
All dev results: Alpaca **SIP** 1-minute bars (primary, verdict source); Alpaca IEX 1-minute (sensitivity only).
Robinhood minute bars are flat filler before ~2026-10-28 (robinhood_probe.json), so Robinhood supplies no dev bars.
SIP dev: 269 sessions, 2,409 events, 134 skipped (coverage < 85%). IEX dev: 1,490 skipped (coverage < 85%).

## Dev results, SIP, 2R target, min |gap| 3% (summary_sip_dev.json)
| Variant | n | expR @0.05% | expR @0.10% | 95% CI (day-clustered) | quarters + |
|---|---|---|---|---|---|
| V1_gapdown_shorts | 148 | -0.036 | -0.130 | [-0.217, 0.143] | 2/5 |
| V2_vwap_rejection_shorts | 215 | -0.154 | -0.256 | [-0.327, 0.030] | 2/5 |
| V3_orb | 228 | +0.036 | +0.003 | [-0.094, 0.167] | 3/5 |
| V4_all_setups | 767 | -0.064 | -0.131 | [-0.156, 0.031] | 1/5 |
| V5_all_setups_earnings | 738 | -0.064 | -0.132 | [-0.159, 0.030] | 1/5 |
| V6_all_setups_non_earnings | 29 | -0.065 | -0.091 | [-0.501, 0.379] | 3/5 |

IEX sensitivity (summary_iex_dev.json): V1 57 / -0.245, V2 57 / -0.483, V3 120 / +0.071, V4 302 / -0.051, V5 289 / -0.042, V6 13 / -0.247.
No variant meets the bar on dev. Dev is reported, not a gate; the test window runs once, unchanged.

## SHA-256
- results/trades_sip_dev.csv 558c4fb8fc3aa33da78423e89e191046dbc1ceb84c9374a8ac182551dcc57409 (LF line endings)
- results/trades_iex_dev.csv d8db1f9a76347aaedc4ce3a2eda09b21b1c5e1cae27e49ba7f58d84892967b66 (LF line endings)
- results/sessions_sip_dev.json dea1ab0bdf43f01cd53faa1b774b1bcac676457a36b8d454d8b94da219b62d07
- results/sessions_iex_dev.json 48f2a02de3f91770c297dc0035e16b5f8a59d046a1663a630d26c41e3c095ded
- summary_sip_dev.json fe2460469aa7d4a43b38a1c3ac732ef83ae863d54e8a4b1a3636feeba82664a7
- summary_iex_dev.json 953e7070ef1dac70ce236e521d541839dafdee2c2890ac2434ceda9a86f4d13e
