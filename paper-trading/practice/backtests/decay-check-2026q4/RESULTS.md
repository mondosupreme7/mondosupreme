# Results: Q4 2026 quarterly decay check (`decay-check-2026q4`)

Simulated paper-trading research only. No real brokerage accounts, no live rule changes, no swing-gate changes. Nothing re-tuned.

- **Run:** quarterly decay check, Jan 1, 2027 (ET). Latest close Dec 31, 2026.
- **Data:** Robinhood daily bars, split- and dividend-adjusted, no interpolated bars (the interpolated flag is false on all 501 bars per ETF, 2025-01-02 to 2026-12-31), read-only. Raw prices are not committed.
- **Rule checked:** 5-ETF 200-day trend forward test (SPY, QQQ, IWM, TLT, GLD), frozen in `paper-trading/practice/backtests/round2/PREREGISTRATION-etf-trend-2026-12-11.md`, scorer `etf_trend.py`. It was the only rule live or in a paper forward test. Swing and day-trade entries are already paused, and no study merged since Dec 19 was added as a forward test.
- **Files:** `study.py` (the check script; only the input, helper and output paths differ from the run's copy), `summary.json` (metrics only), `.gitignore`.

## Where the forward test lives: simulated from etf_trend.py, no live state

The decay check **simulated the frozen rule from prices**. It did not read any forward-test book, ledger or state file.

- **Repo:** main has only the round2 prereg, `etf_trend.py` and the sanity file labeled NOT EVIDENCE. `etf_trend.py` fetches bars and prints a score; it keeps no positions. `stocks/paper/ledger.json` has no open positions and no ETF-trend entries. The shadow tracker registry (`stocks/paper/shadow/rules.json`) is empty. The decision logs do not mention the rule. No branch holds ETF-trend state.
- **Box:** the monthly forward-test check (`/workspace/fwd-check-monthly/`) and the earlier Jan 1 forward check (`/workspace/fwd-check-0101/`) hold only copies of the prereg, `etf_trend.py`, `r2lib.py` and saved daily bars. The decay check (`/workspace/qdecay-0101/`) holds `decay.py`, `decay_report.json` and `rh_daily_all.json`. None of these is a tracking log or state file, and the agent stores hold none either.
- **So there is no book, entry flag or open SPY sleeve recorded anywhere.** The "open SPY sleeve" below is the simulated position that the frozen rule holds from the 2026-12-14 open through the 2026-12-31 close. Because no state exists, no paused flag was added anywhere. The pause is recorded here only.

## Verdict: FLAGGED

Both flag conditions hit: trailing-12-month expectancy at 0.10%/side is at or below 0, and the day-clustered 95% lower bound is below 0.

The frozen rule has no stop, so expectancy = mean net return per held sleeve-month.

## Trailing 12 months (Dec 31, 2025 – Dec 31, 2026)

52 rebalance orders, 46 held sleeve-months, 13 rebalance days.

| Cost line | Expectancy per sleeve-month | Day-clustered LB95 | Portfolio return | Positive quarters |
|---|---:|---:|---:|---:|
| 0.05%/side | −0.070% | −1.76% | −0.94% | 2/5 |
| **0.10%/side (stress)** | **−0.085%** | **−1.78%** | **−1.08%** | 2/5 |
| Frozen prereg cost (0.05% + half Corwin–Schultz spread) | −0.112% | −1.81% | −1.33% | 1/5 |

Gross expectancy before costs: −0.055% per sleeve-month.

**Robustness, window starting Jan 2, 2026 (at 0.10%/side):** 47 orders, 41 sleeve-months, expectancy −0.097%, LB95 −1.94% (12 rebalance days), portfolio −1.09%. Same flag.

## Forward window (Dec 14 – Dec 31, 2026), simulated

1 simulated order: SPY bought at the 2026-12-14 open on the 2026-11-30 month-end signal, marked at the 2026-12-31 close.

| Cost line | SPY sleeve, marked to close | Portfolio |
|---|---:|---:|
| 0.05%/side | +2.53% | +0.51% |
| 0.10%/side | +2.48% | +0.50% |
| Frozen prereg cost | +2.37% | +0.47% |

Too short for a lower bound (1 rebalance day).

Observation from the same bars, not a decision: at the 2026-12-31 month-end close, SPY closed 1.48% below its 200-day SMA, and the other four ETFs were also below theirs. Under the frozen rule the simulated SPY sleeve would be sold at the next session's open.

## Decision (Director, Jan 1, 2027)

- Pause new entries on this rule.
- The simulated open SPY sleeve exits by its own frozen rule, with no discretionary close and no re-tuning. No live sleeve exists to close (see above).
- Not retired. Rerun the decay check at the next quarterly review, or sooner if the January post-mortem asks, then recommend retire or resume against the original bar.

## Verification

`study.py`, rerun on the saved Robinhood bars, reproduced `decay_report.json` exactly. All numbers above match that report.
