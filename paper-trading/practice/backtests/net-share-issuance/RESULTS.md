Random-control percentile (dev 2016-01..2020-12, 0.10%/side; stopped at dev, test not run): Sharpe 66.7, CAGR 45.1 | P0 net excess over random-control median at 0.10%/side: -0.23%/yr | FAIL
Coverage (Addendum B recount): dev min 93.5% (avg 96.4%), test min 96.4%, Jul 2025-Nov 2026 min 96.4%; months <90%: 0; bounded-rule months touched: dev 0, test 0

# Net share issuance study (PR #291): FAIL at the dev stop (paper only, simulated money, not advice)

Run Thu 2026-12-24 (ET), moved up from Sat 2026-12-26. Code: `study.py` at a061afcc, unchanged. PREREG.md sha256 060fe024...024fa89, matches the store copy.
Dev = rebalances 2016-01..2020-12 (60 holding months, Feb 2016-Jan 2021), per Addendum E. Per Addendum A.2 the study is closed: no re-cuts, no rescue variants. The test window was not simulated or scored.

## Pre-registered bar, scored item by item
| Item | Rule | Dev value (0.10%/side) | Result |
|---|---|---|---|
| Dev stop, section 3 | P0 CAGR >= SPY CAGR - 1 pt/yr | 15.83% vs 16.16% - 1 = 15.16% | PASS |
| Dev stop, section 3 | P0 Sharpe >= SPY Sharpe | 0.885 vs 0.914 | **FAIL** |
| Dev stop, Addendum A.3 / D.1 | Net excess over random-control median > 0 | -0.23%/yr | **FAIL** |
| Test item 2 | >= 60 test months | not run (dev stop) | NOT RUN |
| Test item 4, primary (Addendum A.1) | Above 95th percentile of random control on Sharpe and CAGR | not run (dev stop) | NOT RUN |
| Test, Addendum A.3 | Net excess over random-control median > 0 | not run (dev stop) | NOT RUN |
| Test items 3, 5, 6, 7 | SPY checks: test, quarters, recent Jul 2025-Nov 2026, both halves | not run (dev stop) | NOT RUN |
| Item 8 | Block-bootstrap CI and DSR | not run (dev stop) | NOT RUN |

## SPY comparison (secondary, UNDERPOWERED)
Dev, 0.10%/side: P0 CAGR 15.83% vs SPY 16.16%; P0 Sharpe 0.885 vs SPY 0.914. Realized dev TE vs SPY 1.33%/yr, so the dev MDE vs SPY is 1.66%/yr. Random-control dispersion in dev is 1.80%/yr, so the test MDE vs the control is 2.07%/yr.

## Variants (dev only, logged; only P0 can pass)
| Cost/side | P0 | P1 top decile | P2 net repurchasers | P3 quarterly | P4 equal weight | P5 24-month NI | Eligible universe | SPY | Random median |
|---|---|---|---|---|---|---|---|---|---|
| 0.05% | 15.88 / 0.887 | 16.75 / 0.939 | 16.97 / 0.928 | 16.27 / 0.910 | 14.43 / 0.718 | 19.70 / 1.071 | 16.33 / 0.867 | 16.18 / 0.915 | 16.51 / 0.869 |
| 0.10% | 15.83 / 0.885 | 16.72 / 0.937 | 16.93 / 0.926 | 16.23 / 0.908 | 14.36 / 0.714 | 19.64 / 1.069 | 16.14 / 0.858 | 16.16 / 0.914 | 16.07 / 0.848 |
| 0.15% | 15.79 / 0.882 | 16.68 / 0.935 | 16.88 / 0.924 | 16.19 / 0.906 | 14.28 / 0.711 | 19.58 / 1.066 | 15.96 / 0.849 | 16.15 / 0.914 | 15.62 / 0.828 |

Cells show CAGR %/yr / Sharpe. P0 vs random control (percentile CAGR / percentile Sharpe / net excess vs median %/yr): 0.05%: 35.4 / 58.8 / -0.64; 0.10%: 45.1 / 66.7 / -0.23; 0.15%: 54.8 / 74.2 / +0.18. P5, P3, P2 and P1 beat P0 in dev, but none of them can pass, and none was carried forward.

## Mechanical fixes and data flags
1. No change to `study.py`. The run used a fresh clone at a061afcc.
2. Dev first: the dev screen ran on the 60 dev rebalance rows only, using a row subset held in `scratch/`. The test rows were never simulated. The dev control draws are identical to the prefix of the full Addendum C stream.
3. Data fix, total-return bars: in `/workspace/lowvol/data/sip_all`, IP had negative adjusted prices until 2026-12-07. The engine treats open > 0 as tradable, so IP was never bought. DOW and DWDP were missing from the loader's inputs. All three series were replaced or added from a fresh Alpaca SIP adjustment=all download, the feed and adjustment section 8 specifies. The dev result was the same either way. Before the fix: CAGR 15.87%, Sharpe 0.887, net excess -0.24%/yr, FAIL. After the fix: the numbers above, FAIL.
4. Flag, not fixed: APTV (Delphi, renamed in Dec 2017) has no SIP bars before 2017-11-17. It was held by P0 at 22 dev rebalances but could not be bought. Its SIP bars from 2017-11-17 to 2017-12-04 sit about 3x too high and drop about 72% at the spin-off. This was not repaired because it would mean choosing a replacement series after seeing results.
5. Flag, filled days: flat zero-volume bars show up in holding windows of eligible or held names. In dev these are EMC, CA, MON, XL, PX, SE and BIIB, about 1-20 days each, mostly right after delisting or acquisition. The study does not use the #323 fill path. PARA and INFO are affected only in test, which was not run.

Control draws: 1,000, `default_rng(20261226)`, one stream (Addendum C), full 130-rebalance stream. SHA-256 of the uncompressed control_draws.csv: 70671c8b43d374b740336541c6f71415961f0f97c27c550d69b77baaea34db44. The draw file itself stays out of git. Summaries: `results_dev.csv`, `summary_dev.json`, `coverage_dev_monthly.csv`.
