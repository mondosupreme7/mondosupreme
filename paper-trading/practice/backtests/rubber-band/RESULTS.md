# Results: "Daily rubber band" mean reversion: FAIL at the post-publication screen (paper only, simulated money, not advice)

Run 2026-12-18 (ET). Pre-registration: `PREREG.md` (written before any return for this setup was computed).
The study stopped at Step 1 (post-publication screen on dev data only). **The test window (2016+) was not downloaded or run.**
No tuning, no extra variants. No live rule, gate or workflow was changed.

## Verdict
**FAIL at the screen.** P0 on dev (signals 2005-01-01 to 2015-12-31) at 0.10%/side: **n = 20,333 trades, +0.0029R**,
which is at or below the +0.05R stop line. Per the screen rule, the study stops here.

## Dev screen: P0, signals 2005-01-01 to 2015-12-31
| Cost per side | Trades | Mean net R |
|---|---|---|
| 0.05% | 20,333 | +0.0230 |
| **0.10% (screen)** | **20,333** | **+0.0029** |
| 0.15% | 20,333 | -0.0173 |

- Win rate at 0.10%/side: 56.3%. Median trade +0.218R, but the 5% trimmed mean is -0.010R.
- 652 symbols traded. Exit reasons: mean 10,968; stop 5,394; stop gap 942; time 3,029.
- ETFs only (the 15 fixed ETFs): 884 trades, -0.0024R at 0.10%/side.

By signal year (trades, mean net R at 0.10%/side): 2005 878 / +0.067; 2006 939 / +0.031; 2007 1,602 / -0.024;
2008 3,037 / -0.201; 2009 1,116 / +0.110; 2010 1,598 / +0.024; 2011 2,446 / -0.036; 2012 1,688 / +0.076;
2013 1,582 / +0.176; 2014 2,559 / +0.009; 2015 2,888 / +0.041.

## Data source and coverage
- Dev: Yahoo Finance v8 chart API daily bars, 2003-01-02 to 2016-01-29 (the pre-2016 source PR #258 used; bars after
  2015-12-31 only close dev trades). Split-adjusted OHLC; signals, ATR and fills use dividend-and-split-adjusted prices
  (OHLC scaled by adjclose/close). The $10 screen uses the as-traded close, rebuilt from Yahoo split events, including
  splits after 2016. Dollar volume uses split-adjusted close x volume, where the split factors cancel.
- Universe: Alpaca asset lists (active and inactive, NYSE/NASDAQ/ARCA/AMEX/BATS, 1-5 letter symbols), minus names that are
  clearly not common stock (ETF/ETN/fund/warrant/unit/preferred/right/note), plus the 15 fixed ETFs: 6,898 symbols,
  of which 1,190 are inactive/delisted.
- 5,802 symbols returned Yahoo data; 3,051 have bars on or before 2016-01-29.
- **Survivorship limitation:** Yahoo serves almost no delisted symbols. Only 21 of the 1,190 inactive symbols have dev data.
  So the dev universe is mostly survivors. This biases mean-reversion results upward, because names that fell and never
  recovered or were delisted are missing. The true dev result is therefore likely no better than +0.0029R, so the screen
  FAIL stands despite the gap.
- Alpaca SIP daily starts 2016-01-04 and was not used, because the test window was not touched.
- Data-fetch note: the first attempt used yfinance, which hit HTTP 429 rate limits and silently dropped symbols. Those
  partial files were discarded before any return was computed, and the download was redone with the Yahoo v8 chart API,
  which retries 429/5xx and never saves a failed request as "no data".

## Implementation notes
- z uses SMA20 and the population SD20 of adjusted closes through the signal close. Entry is at the open of t+1, skipped if
  that open is at or below the stop (entry - 2 x ATR14, Wilder, at the signal close).
- Stop: checked from the entry session on. A later open at or below the stop fills at the open; otherwise a low at or below
  the stop fills at the stop.
- Mean exit: the first close with z >= -0.5, sold at the next open. Time stop: sold at the open after the 10th session held.
- One position per name. A position still open at the end of data exits at the last close.
- R = entry - stop. Net R = [exit x (1 - c) - entry x (1 + c)] / R.

## Files
- `PREREG.md`, `study.py` (one pipeline: `fetch-dev`, `screen`; test commands are not added because the screen failed),
  `screen_dev.json`.
- Trade list (`trades_screen_dev.csv`) stays in the data cache outside the repo.

Decision is Director's.
