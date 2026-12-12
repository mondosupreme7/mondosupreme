# ORB shorts only: all three variants FAIL

Dec 12, 2026 (ET). Paper only, informational, not advice. Pre-registration: `PREREGISTRATION-orb-shorts-2026-12-12.md`, committed before any run. Dev results (IEX and SIP) were committed before the test window ran, once per source. Numbers: `summary_orb_iex.json`, `summary_orb_sip.json`.

## Disclosure: the test window is not fresh for this idea
Study 1 (#194/#201) and the #217 report already showed the baseline's ORB-short subgroup on the same Jul 2025-Nov 2026 test window: **+0.174R on 180 trades**, and **-0.061R in dev**; Study 1's SIP comparison showed ORB short -0.05R (119). This study re-examines that subgroup as a whole book and is reported as a re-examination, not fresh out-of-sample evidence. The reproduction below matches those numbers exactly (subgroup: test IEX 180 trades +0.174R; dev 125 trades -0.061R; SIP test 119 trades -0.052R).

## Setup
`orb_sim.py`, a copy of the Study 1 / #217 simulator with one switch that skips any signal that is not an ORB short; all live gates stay. Scored on the variant's own book. Primary: Alpaca IEX 1-minute bars, coverage >= 85%. Sensitivity: SIP 1-minute bars.

## Test window, IEX (primary), Jul 2025 to Nov 2026, 0.05% per side
| Variant | Trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Verdict |
|---|---|---|---|---|---|---|
| (baseline's ORB-short subgroup) | 180 | +0.174 | -0.002 | - | - | - |
| V0 baseline (all setups, reference) | 640 | +0.039 | -0.061 | -0.043 | 5/6 | reference |
| V1 ORB shorts only (proposal) | 205 | +0.174 | 0.016 | +0.073 | 5/6 | FAIL |
| V2 ORB shorts only, no 2R target | 203 | +0.181 | -0.016 | +0.092 | 5/6 | FAIL |
| V3 ORB shorts only, trade cap 5 | 217 | +0.152 | -0.001 | +0.044 | 5/6 | FAIL |

## Test window, SIP (sensitivity)
| Variant | Trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Verdict |
|---|---|---|---|---|---|---|
| (baseline's ORB-short subgroup) | 119 | -0.052 | -0.256 | - | - | - |
| V0 baseline (all setups, reference) | 636 | -0.071 | -0.162 | -0.173 | 3/6 | reference |
| V1 ORB shorts only (proposal) | 131 | -0.011 | -0.198 | -0.102 | 3/6 | FAIL |
| V2 ORB shorts only, no 2R target | 131 | -0.064 | -0.269 | -0.176 | 2/6 | FAIL |
| V3 ORB shorts only, trade cap 5 | 135 | -0.031 | -0.207 | -0.121 | 3/6 | FAIL |

## Dev window, IEX (locked before test)
| Variant | Trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Verdict |
|---|---|---|---|---|---|---|
| (baseline's ORB-short subgroup) | 125 | -0.061 | -0.248 | - | - | - |
| V0 baseline (all setups, reference) | 433 | -0.059 | -0.167 | -0.156 | 0/5 | reference |
| V1 ORB shorts only (proposal) | 136 | -0.103 | -0.278 | -0.154 | 3/5 | - |
| V2 ORB shorts only, no 2R target | 134 | -0.142 | -0.321 | -0.211 | 2/5 | - |
| V3 ORB shorts only, trade cap 5 | 141 | -0.11 | -0.288 | -0.161 | 2/5 | - |

## Dev window, SIP
| Variant | Trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Verdict |
|---|---|---|---|---|---|---|
| (baseline's ORB-short subgroup) | 110 | -0.09 | -0.288 | - | - | - |
| V0 baseline (all setups, reference) | 504 | -0.051 | -0.151 | -0.095 | 2/5 | reference |
| V1 ORB shorts only (proposal) | 122 | -0.131 | -0.308 | -0.173 | 1/5 | - |
| V2 ORB shorts only, no 2R target | 122 | -0.111 | -0.304 | -0.169 | 2/5 | - |
| V3 ORB shorts only, trade cap 5 | 129 | -0.111 | -0.293 | -0.169 | 2/5 | - |

## Reading
On IEX test, V1 makes +0.174R on 205 trades with a CI lower bound of +0.016 and is positive in 5 of 6 quarters, and its neighbors are stable. It still **fails**: the mean is below +0.20R, and walk-forward fails (pooled out-of-sample mean below +0.10R and its CI lower bound is not above 0). V2 and V3 also fail on the mean and on the CI lower bound. On dev, every variant is negative (-0.10R to -0.14R), and on SIP test every variant is negative or flat (-0.011R to -0.064R, all under 150 trades). The IEX test strength does not appear in dev or on SIP, so it looks like a period- and source-specific result, and it was already seen before this study. Nothing here supports trading ORB shorts only.

## Data sources
Alpaca IEX 1-minute regular-session bars (primary) and Alpaca SIP 1-minute bars (sensitivity), cached day files; universe, gap and RVOL from Alpaca SIP daily bars; coverage >= 85%. Robinhood (read-only) not used: minute history starts about Oct 28, 2026.

## Conclusion
No change to the live book; the swing gates are untouched.
