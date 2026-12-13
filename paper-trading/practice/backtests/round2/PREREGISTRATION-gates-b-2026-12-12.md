# Pre-registration: day-trade shadow-log gates, Study B of two (paper only, informational, not advice)
Written Dec 12, 2026 (ET), **before any Study B variant was run on either window**. Study A (`PREREGISTRATION-gates-a-2026-12-12.md`, a separate PR) ran first; it did not run any `blackout` or `day_stop` configuration, and nothing from its results chooses anything here. This study is separate because the queue's seven gates were split into two studies of at most 6 variants. The two gates left are `blackout` and `day_stop`, so this study has **3 variants** (baseline + 2). Splitting them from Study A keeps each study's multiple-testing count small.

## Question
Do the data-release blackout (`blackout`) or the daily loss stop (`day_stop`) cost money, so that relaxing one would add trades worth taking?

## Gate definitions (from `shadow_log.py` `_classify` and `dtlib.R`/`in_blackout`)
| Gate | Live setting | "Gate removed" |
|---|---|---|
| `blackout` | no new entries 8:28-8:32 and 9:58-10:02 ET every day (only 9:58-10:02 can matter, entries start 9:35), plus FOMC 1:58-2:02 PM on FOMC days (the harness's list of FOMC dates) | no blackout window at all |
| `day_stop` | no new entries after realized losses reach -4% of the $1,000 base that day | no daily loss stop |

## Harness, data, windows, costs
Identical to Study A: `round2/gates_sim.py` (copy of `study1-sip/sim.py`, byte-identical to Study A's, sha256 below), `gates_run.py`, `gates_analyze.py`; Alpaca IEX 1-minute day caches, IEX coverage >= 85%; live exits (2R target, breakeven at +1R); dev Jun 1, 2024 to Jun 30, 2025; test Jul 1, 2025 to Nov 30, 2026 run once after the dev results are committed; 0.05% per side, stressed 0.10%. Robinhood minute bars only start about Oct 28, 2026 and are not used. At most 3 worker processes.

## Variants (3 of 6)
V0 baseline. V1 `blackout` removed. V2 `day_stop` removed.

## Levels (fixed now; the removal is the variant, the others are for walk-forward and neighbor stability only)
| Gate | Level 1 | Level 2 | Level 3 = variant |
|---|---|---|---|
| blackout | each window shortened by 1 minute at both ends (9:59-10:01, 1:59-2:01 PM) | no blackout (the variant) | n/a |
| day_stop | stop at -6% | stop at -8% | no stop |

## Scoring and pass bar
Exactly as in Study A: the primary unit is the unlocked cohort (variant trades not in the baseline at the same cost). Pass requires on the test window: n >= 150; mean >= +0.20R at 0.05%; day-clustered 95% CI lower bound > 0 (10,000 resamples of sessions, seed 20261212); cohort mean > 0 at 0.10%; positive in most quarters; walk-forward (`passbar2.walk_forward` over Jun 2024 to Nov 2026, grid = the levels); neighbor stability (the next level toward the live setting has >= 50 trades, mean > 0 and >= 50% of the variant's). A cohort under 150 trades is FAIL (insufficient), not a null. "GATE SUPPORTED" (cohort mean and CI upper bound both below 0) is informational. A PASS would only mean a Director-reviewed proposal, never a rule change; the swing gates are untouched.

## Caveats
`day_stop` can only add trades on days that already lost 4%, so the cohort will probably be small. `blackout` removal only matters for entries inside the window. Sizing is the v1.1 harness (2% risk on a fixed $1,000 base per day). IEX volume is a partial print.

## Frozen code (sha256, same files as Study A)
- `gates_sim.py` 5499a81eecbb7bb2f4aaafdb885fe52f5f2b200498c8f01f8032fcc2c411ede2
- `gates_run.py` a073c0fb3cb422d5f5c9e6c95eceb989a273a6c86516130c4e80d272c43bdc6a
- `gates_analyze.py` da1bf15e07c1729286db8c050aceae904f2f3e56dfb8532c1ca6c909af47c12e
