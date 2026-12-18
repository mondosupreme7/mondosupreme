# Catalyst event study: report (paper only, informational, not advice)

**Result: all 6 variants FAIL on the untouched test window (2025-07-01 to 2026-11-30, Alpaca SIP).**
Per setup, for Director: gap-down shorts (V1) **FAIL**, VWAP-rejection shorts (V2) **FAIL**, ORB (V3) **FAIL**.
No rule change is proposed. Simulated money only; no brokerage order, account or alert call. Swing gates and live rules unchanged.

## Timeline (ET)
- Pre-registration text written 08:07:57, committed in ac12fb5 at 08:59:48. events.csv rebuilt 09:01:02 (labels only), frozen in 9f18efc at 09:01:26.
- Dev run 09:01:39; dev results locked in DEV-LOCK.md, commit daf40c9 at 09:49:41.
- The one test run, SIP: started 09:51:03, finished 11:04. The chained IEX step refused to start (no CAT_TEST_OK), so the same
  pre-registered IEX sensitivity run was started with CAT_TEST_OK=1 at about 11:05 and finished about 11:20. No rerun, no retune.

## Test results, SIP (verdict source), 2R target, min |gap| 3%
| Variant | n | expR @0.05% | expR @0.10% | 95% CI (day-clustered) | quarters + | walk-forward pooled OOS | neighbors (1.5R / 2.5R / gap 4%) | Verdict |
|---|---|---|---|---|---|---|---|---|
| V1 gap-down shorts | 184 | -0.136 | -0.215 | [-0.296, 0.018] | 1/6 | -0.177, FAIL | -0.098 / -0.138 / -0.053, FAIL | **FAIL** |
| V2 VWAP-rejection shorts | 388 | -0.177 | -0.298 | [-0.296, -0.055] | 1/6 | -0.145, FAIL | -0.164 / -0.178 / -0.131, FAIL | **FAIL** |
| V3 ORB | 287 | -0.029 | -0.078 | [-0.155, 0.103] | 2/6 | +0.015, FAIL | -0.014 / -0.059 / -0.019, FAIL | **FAIL** |
| V4 all setups | 1,283 | -0.085 | -0.179 | [-0.147, -0.024] | 0/6 | -0.097, FAIL | -0.081 / -0.101 / -0.056, FAIL | **FAIL** |
| V5 V4 on earnings | 1,204 | -0.082 | -0.177 | [-0.144, -0.021] | 0/6 | -0.091, FAIL | -0.082 / -0.098 / -0.050, FAIL | **FAIL** |
| V6 V4 on non-earnings | 79 | -0.130 | -0.202 | [-0.363, 0.120] | 2/6 | +0.052, FAIL | -0.063 / -0.149 / -0.145, FAIL | **FAIL** |

Why each fails (full bar: n >= 150, expR >= +0.20R, CI low > 0, expR > 0 at 0.10%, positive in most quarters, walk-forward, +/-1-step neighbors):
- V1: negative expectancy; fails every check except n >= 150.
- V2: negative expectancy with CI entirely below 0; fails every check except n >= 150.
- V3: closest to flat (-0.029R) but far below +0.20R; negative at 0.10%; fails every check except n >= 150.
- V4: negative, CI entirely below 0, 0 of 6 quarters positive.
- V5: same as V4 (earnings are about 94% of V4 trades).
- V6: only 79 trades, and negative.
Every variant also fails walk-forward and neighbor stability. Detail: summary_sip_both.json.

## Dev results, SIP (Jun 2024-Jun 2025; reported, not a gate; locked in DEV-LOCK.md)
| Variant | n | expR @0.05% | expR @0.10% | 95% CI | quarters + |
|---|---|---|---|---|---|
| V1 gap-down shorts | 148 | -0.036 | -0.130 | [-0.217, 0.143] | 2/5 |
| V2 VWAP-rejection shorts | 215 | -0.154 | -0.256 | [-0.327, 0.030] | 2/5 |
| V3 ORB | 228 | +0.036 | +0.003 | [-0.094, 0.167] | 3/5 |
| V4 all setups | 767 | -0.064 | -0.131 | [-0.156, 0.031] | 1/5 |
| V5 V4 on earnings | 738 | -0.064 | -0.132 | [-0.159, 0.030] | 1/5 |
| V6 V4 on non-earnings | 29 | -0.065 | -0.091 | [-0.501, 0.379] | 3/5 |

Dev and test agree: nothing is close to +0.20R, and ORB is the least bad in both windows.

## IEX sensitivity (never used for the verdict)
| Variant | dev n / expR | test n / expR | test @0.10% | test CI | test quarters + |
|---|---|---|---|---|---|
| V1 | 57 / -0.245 | 92 / -0.005 | -0.135 | [-0.247, 0.258] | 3/6 |
| V2 | 57 / -0.483 | 153 / -0.149 | -0.312 | [-0.353, 0.068] | 3/6 |
| V3 | 120 / +0.071 | 181 / -0.003 | -0.065 | [-0.153, 0.144] | 4/6 |
| V4 | 302 / -0.051 | 583 / -0.077 | -0.170 | [-0.178, 0.025] | 2/6 |
| V5 | 289 / -0.042 | 549 / -0.056 | -0.153 | [-0.159, 0.051] | 3/6 |
| V6 | 13 / -0.247 | 34 / -0.423 | -0.458 | [-0.753, -0.051] | 0/6 |
IEX agrees: no variant is positive by more than noise, and none reaches +0.20R.

## Data source mix
- Verdict: Alpaca **SIP** 1-minute bars (consolidated). SIP test: 357 sessions, 4,486 events, 206 skipped for minute coverage < 85%.
  SIP dev: 269 sessions, 2,409 events, 134 skipped.
- Sensitivity: Alpaca **IEX** 1-minute bars. IEX test skipped 2,466 events (1,937 coverage < 85%, 529 not in IEX candidates/bars); IEX dev skipped 1,490.
- **Robinhood**: earnings calendar labels (read-only) and daily bars for the gap check (66/66 sample agree within 0.05 pp). Robinhood minute bars are
  interpolated filler before about 2026-10-28, so they supply no replay bars. Cross-check from 2026-10-28 on: 19 catalyst event ticker-days overlap the
  cached Robinhood minute bars (pulled read-only on Dec 12). Robinhood closes are real there (non-zero volume) and track SIP
  closely: median absolute close difference 0.004% to 0.042% per ticker-day, 95th percentile at most 0.19%. This is a price check, not a re-simulation.
- Event candidates and RVOL: Alpaca SIP daily and 5-minute bars (METHOD.md).

## Caveats
- rules.md has no separate "gap-down short" setup, so V1 means the live short triggers (ORB short, VWAP-rejection short) on gap-down catalyst days.
- Events are replayed one at a time, without book-level limits (top-8 rank, 3 trades/day, 2 open, -4% daily stop).
- Float (float_rh_current) is today's Robinhood value, not point in time.
- Some events were skipped for low minute coverage (SIP: 134 dev, 206 test).
- The dev window's 2024Q2 is June 2024 only, so dev has 5 quarters.
- events.csv was rebuilt at 09:01:02, after the pre-registration text (08:07:57) but before commit 9f18efc (09:01:26) and before any results
  (first dev output 09:01:50). Only the labels changed; the variant list and rules did not.
- events_all.csv (all 26,400 candidates, 3.4 MB) is **on the box only** (/workspace/catalyst-study/repo/paper-trading/practice/backtests/catalyst-events/);
  it is not committed. build_events.py rebuilds it.
- Catalyst labels other than earnings are undercounted (METHOD.md). Six variants were tested, so any single pass would have been weak evidence.
- Live check against Stock Trader's auto-grader: the grades are in stocks/day-trade/grades/ on main (#240), not paper-trading/practice/day-trade-grades/.
  As of 08:10 ET Dec 16 they cover 5 sessions (Dec 9-15): 9 graded ideas, 4 triggered, all 4 shorts and all 4 lost (-1.0R each, -4.3R net).
  That is far too few to confirm or contradict the backtest, but it points the same way (negative).

## Files
results/trades_iex_test.csv, results/sessions_{sip,iex}_test.json, summary_sip_both.json, summary_iex_both.json.
results/trades_sip_test.csv (2.37 MB, 19,732 rows) is committed split in two parts, results/trades_sip_test.part1.csv and
results/trades_sip_test.part2.csv (each keeps the header row). To rejoin: `cat results/trades_sip_test.part1.csv <(tail -n +2 results/trades_sip_test.part2.csv) > results/trades_sip_test.csv`;
the rejoined file must have SHA-256 9e7e5e2e26663668....
events_all.csv is also on the box only.
SHA-256: trades_sip_test.csv 9e7e5e2e26663668..., trades_iex_test.csv 2ce74dac60f75543..., sessions_sip_test.json 4b6372dba803cdd7...,
sessions_iex_test.json 0e24f21c9033cf8e..., summary_sip_both.json 796f92f7866b1715..., summary_iex_both.json 3bc34e1c0840db71....

## Algorithm
1. **Question each requirement.** The question was whether catalyst days give the live setups an edge. Answer: no, on 1,283 SIP test trades for the full
   rule set the expectancy is -0.085R. Requiring a catalyst label did not rescue any setup. The live book also trades unlabeled gap days, which this study
   excluded; that is a different question and was not tested.
2. **Delete.** Drop catalyst-only day trading as a route to a profitable setup. Do not add variants or loosen gates to chase one; every subgroup is negative.
3. **Simplify.** Keep the live rules as they are and keep day-trade entries paused, as Director decided on Dec 12.
4. **Accelerate.** History gives hundreds of trades per window instead of about 3 live samples a day, so a fail is known in hours. Per-day checkpoints let an
   interrupted run resume.
5. **Automate.** The harness (cat_run.py, cat_analyze.py) and the frozen event list can score the Saturday hypothesis queue unchanged. Next ideas should
   come from the queue and be pre-registered the same way.

Rebuild: the raw files removed to slim this PR (events.csv, results/trades_*.csv including the trades_sip_test parts, and results/sessions_*.json) are regenerated by running, in order from this folder, `python3 build_events.py` (reads the saved inputs in /workspace/catalyst-study/work/), then `CAT_OUT=results python3 cat_run.py dev sip`, `CAT_OUT=results python3 cat_run.py dev iex`, `CAT_OUT=results CAT_TEST_OK=1 python3 cat_run.py test sip` and `CAT_OUT=results CAT_TEST_OK=1 python3 cat_run.py test iex` (CAT_OUT puts trades_* and sessions_* in results/; the test runs need CAT_TEST_OK=1 and no `.test_ran_<src>` marker in results/); the summaries are reproduced with `CAT_OUT=results python3 cat_analyze.py sip both` and `CAT_OUT=results python3 cat_analyze.py iex both`, and the SHA-256 values above check the rebuilt files.
