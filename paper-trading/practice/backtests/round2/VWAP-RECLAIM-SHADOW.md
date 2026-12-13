# Shadow-log 5-minute VWAP reclaim: all five variants FAIL

Dec 12, 2026 (ET). Paper only, informational, not advice. Pre-registration: `PREREGISTRATION-vwap-reclaim-shadow-2026-12-12.md`, committed before any run. Dev results (IEX and SIP) were committed before the test window ran, once per source. Numbers: `summary_reclaim_iex.json`, `summary_reclaim_sip.json`.

## What was tested
The engine's own shadow definition (`shadow_log.py` `_vwap_reclaim`, `_settle_reclaim`): 5-minute bars, 5-minute-bar VWAP; long = bar trades below VWAP and closes above it (short mirror); first per symbol per side per session; entry at the signal bar close; stop at that bar's low/high; exit at the stop on a later bar, else the session close. No live gates, as in the shadow log. Universe: names with gap >= 3% and RVOL >= 2x that are in the cached sessions (about 36 a day), **not** the shadow log's much larger watchlist-plus-screened list (a stated limitation).

## Test window, IEX (primary), Jul 2025 to Nov 2026, 0.05% per side
| Variant | Trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Verdict |
|---|---|---|---|---|---|---|
| V0 baseline (live book, reference) | 640 | 0.039 | -0.061 | -0.043 | - | reference |
| V1 shadow reclaim, both sides (proposal) | 12743 | -0.01 | -0.071 | -0.122 | 2/6 | FAIL |
| V2 long only | 6386 | -0.023 | -0.117 | -0.13 | 2/6 | FAIL |
| V3 short only | 6357 | +0.002 | -0.115 | -0.114 | 4/6 | FAIL |
| V4 from 10:30 | 1527 | -0.037 | -0.195 | -0.208 | 3/6 | FAIL |
| V5 live exit (2R, breakeven) | 12743 | -0.062 | -0.088 | -0.153 | 0/6 | FAIL |

## Test window, SIP (sensitivity)
| Variant | Trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Verdict |
|---|---|---|---|---|---|---|
| V0 baseline (live book, reference) | 636 | -0.071 | -0.162 | -0.173 | - | reference |
| V1 shadow reclaim, both sides (proposal) | 28716 | -0.138 | -0.185 | -0.243 | 0/6 | FAIL |
| V2 long only | 14351 | -0.143 | -0.214 | -0.246 | 1/6 | FAIL |
| V3 short only | 14365 | -0.134 | -0.228 | -0.241 | 0/6 | FAIL |
| V4 from 10:30 | 3568 | -0.186 | -0.284 | -0.34 | 0/6 | FAIL |
| V5 live exit (2R, breakeven) | 28716 | -0.11 | -0.133 | -0.205 | 0/6 | FAIL |

## Dev window, IEX (locked before test)
| Variant | Trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Verdict |
|---|---|---|---|---|---|---|
| V0 baseline (live book, reference) | 433 | -0.059 | -0.17 | -0.156 | - | reference |
| V1 shadow reclaim, both sides (proposal) | 6229 | -0.008 | -0.133 | -0.123 | 1/5 | - |
| V2 long only | 3086 | -0.058 | -0.231 | -0.164 | 2/5 | - |
| V3 short only | 3143 | +0.042 | -0.264 | -0.082 | 2/5 | - |
| V4 from 10:30 | 752 | -0.188 | -0.373 | -0.339 | 1/5 | - |
| V5 live exit (2R, breakeven) | 6229 | -0.065 | -0.123 | -0.153 | 0/5 | - |

## Dev window, SIP
| Variant | Trades | Mean R | CI lower | Mean R @0.10% | Quarters + | Verdict |
|---|---|---|---|---|---|---|
| V0 baseline (live book, reference) | 504 | -0.051 | -0.153 | -0.095 | - | reference |
| V1 shadow reclaim, both sides (proposal) | 18279 | -0.089 | -0.178 | -0.202 | 1/5 | - |
| V2 long only | 9144 | -0.147 | -0.341 | -0.249 | 1/5 | - |
| V3 short only | 9135 | -0.03 | -0.283 | -0.155 | 2/5 | - |
| V4 from 10:30 | 2087 | -0.274 | -0.417 | -0.428 | 0/5 | - |
| V5 live exit (2R, breakeven) | 18279 | -0.087 | -0.151 | -0.186 | 0/5 | - |

## Reading
Every variant is at or below zero on the test window on IEX, and clearly negative on SIP. None is near +0.20R. V5 (live exit rules) is the worst of the both-sides versions and its CI is below zero. All variants fail walk-forward and neighbor stability. The signal has thousands of trades, so the failure is not a sample-size problem. The live shadow log's +0.034R on 1,206 December signals is consistent with a zero-mean signal.

## Data sources
Alpaca IEX 1-minute regular-session bars (primary) and Alpaca SIP 1-minute bars (sensitivity), cached day files; universe, gap and RVOL from Alpaca SIP daily bars; coverage >= 85%. Robinhood (read-only) not used: minute history starts about Oct 28, 2026.

## Conclusion
Do not promote the shadow 5-minute VWAP reclaim. Nothing changes in the live book; the swing gates are untouched.
