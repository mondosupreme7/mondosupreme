# Dojidad momentum swing setup (5-EMA / 10-SMA cross) on point-in-time S&P 500: FAIL at the dev screen (paper only, simulated money, not advice)

Run Sat 2026-12-19 (ET). Pre-registration: `PREREG.md` (written 2026-12-18 before any return for this setup was computed).
The dev screen failed, so the test window (2016+) was **not run** and no 2016+ returns were computed or viewed.
No live rule, gate or workflow was changed.

## Verdict
**FAIL (dev screen).** P0 on dev 2005-2015 at the verdict cost floor of 0.10%/side: **33,953 trades, -0.1245R** per trade.
The screen stops the study if P0 at 0.10%/side is <= +0.05R (or has < 75 trades). All variants P0-P4 are negative at 0.10%/side.

## Dev screen (entries 2005-01-01 to 2015-12-31, Yahoo v8 daily, OHLC scaled by adjclose/close)
| Variant | Trades | Mean R @0.05% | Mean R @0.10% | Mean R @0.15% | Day-clustered 95% CI (R @0.10%) | Quarters positive |
|---|---|---|---|---|---|---|
| **P0 (primary)** | 33,953 | -0.031 | **-0.125** | -0.218 | [-0.189, -0.058] | 16/44 |
| P1 + close > SMA50 | 26,852 | -0.050 | -0.148 | -0.246 | [-0.212, -0.081] | 13/44 |
| P2 + close > SMA200 | 25,154 | -0.021 | -0.121 | -0.222 | [-0.191, -0.051] | 13/44 |
| P3 gap-up confirmation | 16,891 | +0.004 | -0.047 | -0.098 | [-0.113, +0.021] | 17/44 |
| P4 = P1 + P2 | 22,331 | -0.046 | -0.148 | -0.251 | [-0.217, -0.078] | 12/44 |

P0 details at 0.10%/side: win rate 27.7%, median -1.076R, 5% trimmed mean -0.413R, median hold 5 sessions.
Exits: stop 18,541; stop gap 2,318; cross exit 13,092; delisted/end of data 2.
Gross of costs P0 averages +0.062R, so costs decide the sign: 1R is only about 1.8% of the entry price (median), and
0.10%/side on both sides costs about 0.1R per trade.
P0 SD 3.00R, day design effect 2.39, MDE (80% power) 0.070R. The sample is ample; the result is negative, not inconclusive.
Note: 1R is tiny when EMA5 sits just under the entry open. Trades with 1R < 0.5% of entry (about 4% of trades) pull the
mean down; dropping them (not a pre-registered rule, shown only as a sensitivity) leaves P0 at -0.063R at 0.10%/side, still below +0.05R.

## Trade-count check against the pre-registration
The brief estimated 34,034 dev P0 trades. This run has 33,953. Matched on (symbol, signal date), 99.8% of matched trades
share the same exit date and 99.2% the same exit reason. The differences: BF.B and BRK.B (178 trades) are counted here
under their dotted tickers; CPWR and EP (88 trades) are excluded as corrupt Yahoo series (see below); a handful of
trades differ at series edges.

## Survivorship and coverage (dev)
- Universe: point-in-time S&P 500 from fja05680/sp500 (snapshots to 2026-08-18), removed names included.
  775 tickers were members at some point in 2003-2015; 432 have usable dev data.
- **Member-day coverage 2005-2015: 63.9%** (2005: 52.8%, 2010: 64.9%, 2015: 73.3%). 343 tickers have no usable dev data:
  225 have no history in any free source, and 118 are covered only from 2016-01-04 by the Alpaca SIP backfill of removed
  members (`breadth-count/alpaca_missing/split.json`), which cannot fill pre-2016 gaps. The 113 names quoted as still
  missing are a subset of the 225.
- Uncovered member-days: 265,763 from names with no history anywhere, 219,508 from names covered only from 2016, 11,952 partial gaps.
- Data quality: CPWR, EP and MI are corrupt Yahoo series (>70% flat O=H=L=C bars) and count as coverage gaps, as in #268.
- **Loser bound** (uncovered member-days produce trades at the covered rate; each such trade counts as a loser), P0:
| Bound | @0.05% | @0.10% | @0.15% |
|---|---|---|---|
| All uncovered member-days, -1R each (~19,169 trades) | -0.381 | **-0.440** | -0.500 |
| All uncovered member-days, average losing trade each | -0.408 | -0.503 | -0.597 |
| Only names with no history anywhere, -1R each (~10,246 trades) | -0.256 | **-0.327** | -0.399 |
| Only names with no history anywhere, average losing trade each | -0.274 | -0.368 | -0.461 |
The missing names are mostly removed or delisted members, so the true dev result is likely worse than the observed -0.125R.
The bound is a worst case, not an estimate.

## Test window
Not run, per the screen rule. No test coverage or test bound is reported because 2016+ was not touched.

## Data sources
- Membership: fja05680/sp500 historical constituents (`/workspace/stock-trader/dojidad-count/sp500_hist.csv`), as used in #268.
- Dev prices: Yahoo Finance v8 chart API daily bars from the SetupAlpha #268 cache (`/workspace/setupalpha/data/yahoo_dev`),
  with the rubber band study's v8 cache (`/workspace/rubber-band/data/dev_chart`) as fallback. OHLC scaled by adjclose/close
  (split- and dividend-adjusted). yfinance was not used. Bars after 2016-01-29 are not loaded; later bars only close dev trades
  up to 2016-01-29.
- Backfill check: Stock Trader's 143 removed members from Alpaca SIP daily (split-adjusted, `split.json`) start 2016-01-04,
  so they add nothing to dev; they are used only to classify which dev gaps could be filled later.
- Alpaca SIP 2016+ was not loaded.

## Implementation notes
- EMA5 = close.ewm(span=5, adjust=False); SMA10/21/50/200 on closes. Signal at close t: EMA5 crosses above SMA10 and close > SMA21.
  Entry at the open of t+1. Stop = EMA5(t) x 0.995, fixed; fills at the stop, or at the open if the open is below it, checked from
  the entry day on. Skip if the entry open <= stop. Cross exit: first close with EMA5 crossing below SMA10, sold at the next open;
  if that open is <= stop, the stop fill applies. One position per name; a new signal is allowed at the close of the exit day.
- A held name whose data ends exits at its last close.
- 200 sessions of history required (brief section 2). Membership is the latest snapshot on or before the signal date.
- R = [exit x (1 - c) - entry x (1 + c)] / (entry open - stop).
- Bootstrap: 10,000 resamples clustered by signal day, seed 20261218.
- Controls (random eligible-day entries, RSI(2) #258, swing baseline #257) are test-window checks and were not run.

## Files
- `PREREG.md`, `study.py` (one pipeline: `python3 study.py screen`; no test command exists because the screen failed),
  `screen_dev.json`, `quarters_dev.csv`, `.gitignore` (scratch/). Trade lists stay in git-ignored `scratch/`.

Decision is Director's.
