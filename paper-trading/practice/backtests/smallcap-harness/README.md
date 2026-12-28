# Small-cap study harness

Reusable backtest harness for small-cap / fast-signal paper-trading research (simulated money only). A study imports `smallcap_harness.py`, supplies candidate rows, and gets eligibility, frozen costs, controls, stats and the pass-bar verdict in one call. No trading code, live rule or swing gate is touched.

Data stays on the box under `/workspace/smallcap-universe/` (SEC fails-to-deliver universe of listed common stocks, Alpaca SIP daily bars from 2016-01-04 including delisted names). Nothing in this folder is data. Override paths with `SMALLCAP_DATA_DIR`, `SMALLCAP_CACHE_DIR`, `SMALLCAP_COSTMODEL_DIR`.

## Quick start

```python
import sys; sys.path.insert(0, "paper-trading/practice/backtests/smallcap-harness")
import smallcap_harness as h

panel = h.load_panel("dev")                      # dev 2016-01-01..2020-12-31; bars after 2020-12-31 are never read
print(h.mde_pretest(panel, n_signal_days=257))    # pre-test power check (dev only)

cands = signals   # DataFrame: date, symbol, side, entry, exit, hold_days, stop_pct (optional)
res, trades = h.run_study(panel, cands, arm="primary", n_seeds=200, label="my idea")
print(h.summary_markdown(res))
res_s, _ = h.run_study(panel, cands, arm="sens1m")  # sensitivity, no-rescue
```

Test window (locked): `h.load_panel("test", unlock_test=True, prereg_path="PREREG.md", prereg_sha256="<sha256>")`. It refuses unless the flag is set and the sha256 matches a `PREREG.md` that is committed in git and unmodified. When the test window runs, the Jul 2025-Nov 2026 slice is reported separately.

## Candidate rows (signal interface)

| column | values |
|---|---|
| `date` | signal date (the session whose close, or open for `entry="open"`, the study decides on) |
| `symbol` | ticker as in the universe bars |
| `side` | `long` (default) or `short` |
| `entry` | `close` (signal-date close, default), `next_open` (open of the next session), `open` (signal-date open, e.g. gap studies) |
| `exit` | `hold` with `hold_days`=N, `overnight` (close -> next open; needs `entry="close"`), `intraday` (open -> close same day; needs an open entry) |
| `hold_days` | N sessions. Close entry: exit at the close N sessions later. Open entries: exit at the close of the N-th session counting the entry session (N=1 is open -> close). |
| `stop_pct` | optional stop distance as a fraction (0.08 = 8%). Long stop = entry x (1 - stop); short mirrored. |

Rules:
- Eligibility and cost inputs use the prior close: the bar before the signal date.
- Gap-through stops fill at the gap open; otherwise a touched stop fills at the stop price. Stops are checked from the session after a close entry, and from the entry session for open entries.
- A name whose series ends before the planned exit (delisted, acquired) exits at its last available close.
- A trade whose planned exit falls after the window end while the series is still alive is dropped as incomplete, so dev never reads 2021 bars.
- Prices are split-adjusted with Alpaca corporate actions (same adjustment as the cost-model build). Spin-offs and special distributions are not adjusted.

## Eligibility

- `primary`: prior close >= $5 and prior 20-day median dollar volume >= $5M, with cost inputs available.
- `sens1m`: same with >= $1M. Every output labels it "sensitivity, no-rescue"; it cannot rescue a failed primary result.

## Costs (frozen)

Per side = max(0.10%, 1.5 x h + 0.10 x sigma20 x sqrt(order_$ / ADV20_$)), h = half the 20-day Corwin-Schultz spread, inputs at the prior close of each side's day. The function is imported unchanged from `../smallcap-costmodel-1226/study.py` (PR #462) and its sha256 is recorded in every result. Never recalibrate.

Reported lines: order sizes $200, $10k (primary), $100k, each at 1x, 1.5x and 2x. The 2x stress line is in every summary. Net = gross - entry cost - exit cost.

## Controls

- Same-date random control: on each signal date, draw as many names as the strategy traded that date from the same eligible universe, with the same side, entry, exit, hold and stop; 200 seeds by default. Reports the random mean, the random 95th percentile, and gross excess vs the random mean.
- Equal-weight same-date eligible universe (mean, median and 10% trimmed excess), for comparison with screen reports.
- SPY over each trade's own entry/exit timing; gross excess vs SPY.

## Stats and pass bar

Trades, mean, median and 10% trimmed mean per trade, win rate, average win / average loss, profit factor, average hold, max drawdown (equal-weight cohort curve, net $10k), expectancy in R (stop distance, or `r_equiv` supplied by the study), day-clustered bootstrap LB95, quarterly breakdown with share of positive quarters, by-year table, and a diagnostic excluding the flagged dev years (not a selection rule).

`mde_ir(n)` = 2.80 / sqrt(N signal-day clusters); `mde_pretest` adds the dev dispersion of random-basket daily returns. Underpowered if MDE IR > 0.8.

Pass bar (primary arm): >= 150 trades; expectancy >= +0.2R; day-clustered LB95 of net $10k > 0; positive at 2x cost ($10k); positive in most quarters (net $10k); gross edge >= 0.40%; gross excess over SPY >= 0.40%; gross excess over the same-date random control >= 0.40%. A sensitivity arm is always reported as "SENSITIVITY, NO-RESCUE".

## Coverage tags

Dev years 2016-2019 are tagged FLAG (delisted coverage under 90%) in every output, using the conservative primary $5M lower bound from `../smallcap-costmodel-1226/ADDENDUM-coverage.md`: 2016 84.1%, 2017 71.1%, 2018 84.7%, 2019 83.2%; 2020 91.8% ok.

## Files

- `smallcap_harness.py`: the module.
- `test_harness.py`: offline checks on synthetic bars (window lock, gap-through and intraday stops, short stop, delisting exit, overnight/intraday timing, frozen cost formula).
- `validation/validate_dev.py`, `validation/VALIDATION.md`: dev-only validation.

Runtime on the box: panel load about 4 s (cached), one study with 200 random seeds about 15-30 s.

## Shared daily table

`load_panel` reads the shared table at `/workspace/smallcap-universe/table/` (partitioned by year). See `TABLE.md` for the schema, the loader `smallcap_table.py`, the rebuild command, the test-window lock and the rule that `fwd_` columns are outcome labels and never features.
