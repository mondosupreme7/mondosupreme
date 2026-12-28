# Shared small-cap daily table

One daily table that studies can query instead of pulling data again. Simulated paper-trading research only. The data stays on the box and is never committed.

- Path: `/workspace/smallcap-universe/table/year=YYYY/part.parquet`, partitioned by calendar year, zstd. Metadata and source hashes: `/workspace/smallcap-universe/table/_manifest.json`.
- Override the path with `SMALLCAP_TABLE_DIR`.
- Built by `build_table.py` from the existing `/workspace/smallcap-universe/` files (SEC fails-to-deliver universe, listed common stocks, Alpaca SIP daily bars from 2016-01-04, delisted names included). Nothing is downloaded.

## Rebuild

```bash
cd paper-trading/practice/backtests/smallcap-harness
python build_table.py            # writes /workspace/smallcap-universe/table/ (about 40 s, about 2.2 GB)
```

The build writes to a temporary folder next to the table and swaps it in, so readers never see a half-written table. It uses one process. Peak memory is about 3 GB.

## Loader

```python
import sys; sys.path.insert(0, "paper-trading/practice/backtests/smallcap-harness")
import smallcap_table as t

X = t.load_table("dev")                                  # features only, 2016-01-01..2020-12-31
X = t.load_table("dev", drop_sp500=True, eligible="primary")
Y = t.load_labels("dev")                                 # keys + fwd_ outcome labels (never features)

# test window (locked): needs unlock_test plus the committed PREREG.md path and sha256
X = t.load_table("test", unlock_test=True, prereg_path="PREREG.md", prereg_sha256="<sha256>")
```

`smallcap_harness.load_panel("dev")` and `load_panel("test", unlock_test=True, prereg_path=..., prereg_sha256=...)` now read this table. The API and the returned panel are unchanged. `build_panel_from_raw()` keeps the old raw build for checking.

## Test-window lock

Rows dated 2021-01-01 or later are returned only for `window="test"` with `unlock_test=True` and the path and sha256 of a `PREREG.md` that is committed in git and unmodified. This is the same check as `smallcap_harness.check_window`. A dev read opens only the year partitions 2016-2020 and fails if any returned row is dated 2021 or later. The lock covers the `fwd_` columns too.

## Outcome labels: never use as features

`fwd_ret_1d`, `fwd_ret_5d`, `fwd_ret_10d`, `fwd_ret_20d`, `fwd_ret_40d`, `fwd_ret_60d` and `fwd_exit_60d` are **outcome labels**. They look into the future. Never use them as features, filters, ranking inputs or to choose signals. `load_table()` leaves them out unless `include_labels=True`, and refuses them in `columns=` unless that flag is set. `load_labels()` returns only the keys and the labels, so features and labels stay separate.

## Schema (one row per symbol, date and episode)

| column | meaning |
|---|---|
| `symbol`, `date` | ticker as traded (`.` written as `-`) and session date |
| `ep` | stable episode id from `episodes_classified.parquet`. Join key for event calendars: `(symbol, date, ep)`. `(symbol, date)` alone is not unique: a few symbols have two overlapping episodes (26 dev rows). |
| `open`, `high`, `low`, `close`, `volume` | Alpaca SIP daily bars, raw (unadjusted) |
| `dollar_volume` | `close * volume` |
| `adv20` | 20-day median dollar volume at this close (needs 15 of 20 valid values) |
| `cs20`, `cs20_half` | 20-day Corwin-Schultz spread at this close, and half of it (`h` in the frozen cost formula) |
| `sigma20` | 20-day stdev of daily log split-adjusted close returns (harness `sig20`) |
| `adjf`, `a_open`, `a_high`, `a_low`, `a_close` | split-adjustment factor and split-adjusted prices, same as the harness |
| `prior_close`, `prior_adv20`, `prior_cs20_half`, `prior_sigma20` | prior bar of the same episode, NaN across gaps over 20 calendar days. These are the inputs a trade decided on this date uses. |
| `cost_side_10k` | frozen cost per side at a $10k order, using the prior-close inputs with the harness fallback (prior, then same day, then constants 2% / 5% / $5M). `max(0.10%, 1.5*h + 0.10*sigma20*sqrt(10000/ADV20))`. Imported unchanged from the cost model; never recalibrated. |
| `cost_side_10k_2x` | 2x stress line |
| `eligible_5m` | primary arm: prior close >= $5, prior ADV20 >= $5M, prior cost inputs present (same as `eligibility_mask(df, "primary")`) |
| `eligible_1m` | sensitivity arm, no-rescue: same with prior ADV20 >= $1M |
| `sp500_member` | point-in-time S&P 500 membership (see below). Small-cap studies drop these rows by default; the harness panel keeps them, as before. |
| `delisted` | the episode's last bar is before the last calendar session in the data (2026-12-10): delisted, acquired or otherwise ended |
| `episode_last_date` | last bar date of the episode |
| `is_spy` | SPY rows (calendar and benchmark), not part of the universe |
| `fwd_ret_Nd` | **label.** Split-adjusted close-to-close return N bars ahead within the episode, same as a harness close-entry hold of N sessions. If the episode ends first and is delisted, the exit is the last available close (harness `delisted_last_close`). NaN if the future is unavailable because the series is still alive at the end of the data. |
| `fwd_exit_60d` | **label.** `planned`, `delisted_last_close` or `unavailable` for the 60-day horizon |

The stored `fwd_` values use all bars through 2026-12-10. When the loader returns labels for a window, it recomputes them on that window's own rows, so a dev label never uses a 2021 bar: if the horizon runs past 2020-12-31 and the series is still alive, the label is NaN, matching the harness dropping incomplete trades. Test labels stop at 2026-11-30.

## S&P 500 flag

Point-in-time, from `/workspace/survfree-data/fja_intervals.csv` (ticker, start_date, end_date), the same file the scout screens use. A row is a member when `start_date <= date < end_date`; an empty end date means still a member. The tickers in that file are the tickers as traded at the time, which matches the bars (for example YHOO until 2017-06-16, then removed; FB until 2022-06-08, META from 2022-06-09). The interval file runs through 2026-12-21, and its open members match the current member list. Share classes are matched by ticker as written, so a class listed under another ticker can be missed.

## Event calendar join

No event columns are stored. Join Scout's earnings / 8-K calendar on `(symbol, date, ep)`, or on `(symbol, date)` where the symbol has one episode on that date.

## Validation (dev 2016-2020 only)

- The dev panel read from the table is exactly equal to the pre-table cached panel (same columns, dtypes, row order and values).
- `validation/validate_dev.py` through the table-backed `load_panel`: random signal excess vs the same-date random control -0.026%; weekly loser reversal excess vs the equal-weight universe +0.195% / +0.315% / +0.285% / +0.482%. Identical to the #473 results; only runtimes differ.
- `eligible_5m` equals the harness primary eligibility on every dev row.
- Forward labels equal `simulate()` gross returns for close-entry holds of 1, 5, 10, 20, 40 and 60 sessions on 4,000 random dev rows, including delisted exits and NaN placement.
- `test_harness.py`: 7 tests pass. Locked test reads are refused for `load_table`, `load_labels` and `load_panel`.
