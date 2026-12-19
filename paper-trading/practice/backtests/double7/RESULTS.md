# Connors Double 7, long only, liquid US stocks: FAIL on the test window (paper only, simulated money, not advice)

Run Sat 2026-12-19 (ET). Pre-registration: `PREREG.md` (Stock Trader, written 2026-12-18 before any return for this setup was computed).
The post-publication dev screen passed, so the test window (2016+) was run exactly once. No tuning, no extra variants.
No live rule, gate or workflow was changed. Pipeline: `study.py` (`screen`, then `test`).

## Verdict
**FAIL.** P0 on the test window at 0.10%/side (the brief's verdict cost floor): **52,614 trades, +0.029R** per trade
(mean net +0.27%/trade). It misses the +0.20R bar, its day-clustered 95% CI [-0.008, +0.064] includes 0, and it trails
SPY over the same holding windows in both halves. Only P0 could pass.

## Dev screen (post-publication 2009+, signals 2009-01-01 to 2015-12-31, Yahoo v8 daily)
Screen rule (brief section 1): stop if P0 mean net R at 0.10%/side is <= +0.05, or its CI includes 0 and the point
estimate is under +0.1R. Also stopped if fewer than 75 trades.

| Variant | Trades | Mean R @0.05% | Mean R @0.10% | Mean R @0.15% | Mean net %/trade @0.10% | Day-clustered 95% CI (R @0.10%) |
|---|---|---|---|---|---|---|
| **P0 (primary)** | 19,310 | +0.135 | **+0.110** | +0.085 | +0.54% | [+0.072, +0.146] |
| P2 no 200-day filter | 28,940 | +0.122 | +0.099 | +0.076 | +0.58% | [+0.060, +0.136] |
| P3 no 60-bar time stop | 19,310 | +0.135 | +0.110 | +0.085 | +0.54% | [+0.072, +0.146] |
| P0 excluding RSI(2)-overlapping trades | 8,101 | +0.254 | +0.228 | +0.203 | +1.08% | [+0.192, +0.263] |
| P1 15:50 signal / MOC fill | untestable: needs 15:49 one-minute bars; none exist before 2016 in our data | | | | | |

P0: 19,310 trades, +0.110R > +0.05R, CI above 0, so the screen passed and the test ran.
P0 by signal year at 0.10%/side (trades / mean R): 2009 1,944 / +0.218; 2010 2,481 / +0.084; 2011 2,539 / -0.017;
2012 2,668 / +0.179; 2013 3,091 / +0.215; 2014 3,695 / +0.081; 2015 2,892 / +0.032.
58.1% of dev P0 signals fall within +-2 sessions of an RSI(2) signal on the same name (brief: 56.8% on 2016+).
P3 equals P0 because only 3 dev trades hit the 60-bar stop.

### Dev coverage and survivorship bound
- Universe: 6,883 US symbols from the Alpaca asset lists (active + inactive, listed exchanges), ETFs dropped; 1,190 inactive.
- Yahoo v8 has bars for 3,037 of them, and 2,928 have 200+ bars by 2015. **Only 21 of the 1,190 inactive symbols have dev data** (20 with 200+ bars).
- Bound: the 1,169 missing inactive names are imputed at the covered rate (6.36 P0 trades per covered symbol, about 7,433 trades), each counted as a loser:
  - at -1R each: P0 dev mean = **-0.199R**;
  - at the average losing P0 trade (-0.89R): **-0.168R**;
  - at the worst P0 trade (-9.17R): -2.47R.
- Caveat: many missing inactive names were probably never liquid enough (raw close > $10, ADV20 >= $100M) to trade, so this bound is harsh.
  Even so, the dev pass is not robust to the missing delisted names, and the true dev edge may be much smaller.
- Universe note: the rubber band universe build (#266) did not drop leveraged ETFs/ETNs by name (ProShares Ultra, etc.).
  551 dev P0 trades (36 symbols) are in names that Stock Trader's Double 7 name filter drops. Without them P0 dev is
  18,759 trades, +0.110R at 0.10%/side, CI [+0.073, +0.146]. The screen result is unchanged. The test universe uses
  Stock Trader's filter.

## Test window (signals 2016-01-01 to 2026-11-30, Alpaca SIP daily)
Alpaca SIP starts 2016-01-04, so after the 200-session warm-up the first trades are in late 2016.

| Variant | Trades | Mean R @0.05% | Mean R @0.10% | Mean R @0.15% | Mean net %/trade @0.10% | Day-clustered 95% CI (R @0.10%) |
|---|---|---|---|---|---|---|
| **P0** | 52,614 | +0.050 | **+0.029** | +0.007 | +0.27% | [-0.008, +0.064] |
| P2 no 200-day filter | 91,233 | +0.059 | +0.040 | +0.020 | +0.38% | [+0.009, +0.070] |
| P3 no 60-bar time stop | 52,614 | +0.050 | +0.029 | +0.007 | +0.27% | [-0.007, +0.064] |
| P0 excluding RSI(2)-overlapping trades | 22,794 | +0.185 | +0.163 | +0.142 | +1.04% | [+0.134, +0.192] |
| P1 15:50 signal / MOC fill | untestable: needs 15:49 ET one-minute SIP bars for about 1,800 names over 2016-2026; not in our data | | | | | |

P0 details at 0.10%/side: win rate 65.3%, median +0.276R, 5% trimmed mean +0.129R, average hold 8.8 sessions,
median 15 entries a day, day design effect 9.05. 56.7% of P0 signals overlap an RSI(2) signal (brief: 56.8%).
P0 exits: 7-day high 52,552; delisting/end of data 54; 60-bar stop 8.
P0 by entry year (trades / mean R): 2016 880 / +0.132; 2017 4,279 / +0.154; 2018 4,265 / -0.116; 2019 4,170 / +0.100;
2020 4,558 / -0.116; 2021 7,120 / +0.113; 2022 3,238 / -0.254; 2023 4,324 / +0.028; 2024 6,438 / +0.101;
2025 6,280 / +0.097; 2026 7,062 / -0.004.

### P0 pass bar (test, 0.10%/side)
| Check | Result | |
|---|---|---|
| Sample: n >= 150 and n >= required n | 52,614 trades; required n 3,421 (SD 1.389R, day design effect 9.05); MDE 0.036R | pass |
| Mean net >= +0.20R | **+0.029R** | **FAIL** |
| Day-clustered 95% lower bound > 0 | -0.008R | **FAIL** |
| Positive at 0.10%/side | +0.029R (also +0.007R at 0.15%/side) | pass |
| Positive in most quarters | 27 of 44 quarters 2016Q1-2026Q4 | pass |
| Jul 2025-Nov 2026 positive on its own | 10,857 trades, +0.054R, CI [-0.006, +0.109] | pass (barely) |
| Both halves beat SPY over the same holding window | 2016-2020: -0.10%/trade excess; 2021-2026: -0.33%/trade (SPY dividend-adjusted; split-only SPY gives -0.04% and -0.29%) | **FAIL** |
| Control (a) random entries on eligible days, 1,000 draws, matched by entry year | random mean +0.010R (95th pct +0.017R); p = 0.001 | pass |
| Post-publication 2009+ on its own | 71,924 trades, +0.050R at 0.10%/side (+0.073R at 0.05%, +0.028R at 0.15%) | reported |
| DSR, 1,004 trials (1,000 sleeves + 4 logged variants) | per-trade SR 0.021, DSR 0.857 (skew -30, kurtosis 2,541 from a few data artifacts and crash losses; see below) | reported |
| Neighbor stability | P2 +0.040R, P3 +0.029R at 0.10%/side; neither reaches +0.2R | fail |

The RSI(2)-overlap exclusion is reported as the brief asks (control b). P0 without those trades is +0.163R at 0.10%/side,
still under +0.2R. It is not a pre-registered variant and cannot pass.

### Data artifacts found after the test run (diagnostic only; no trade was removed from the results above)
- Ticker reuse: APC (Anadarko, acquired 2019) is joined to later APC bars, so one 2019 trade exits in 2026-03 (-44R).
- Unadjusted spin-off / corporate-action drops in split-adjusted SIP bars, e.g. NVS 2019-04-09 (Alcon spin-off, -40R),
  RNA 2026-02-27 (-136R), BHVN 2022-10-04 (-110R), CTVA 2026-10-01 (-15R).
- 47 P0 test trades span a flagged one-day jump (|move| > 50%, or split and raw series disagree by > 25%).
  Without them and the APC trade (48 trades), P0 would be +0.036R. The verdict does not depend on them: the 5% trimmed mean is +0.129R.

## Data sources
- Universe: Alpaca asset lists, active + inactive, NYSE/NASDAQ/ARCA/AMEX/BATS (rubber band #266 build for dev;
  Stock Trader's `double7-count/universe.json` for test, same build without the 15 fixed ETFs, plus its ETF/SPAC/warrant/unit/preferred name filter).
- Dev prices (2003-01-02 to 2016-01-29): Yahoo Finance v8 chart API daily bars, split-adjusted OHLC + adjclose + split events,
  reused from the rubber band #266 cache (`/workspace/rubber-band/data/dev_chart`). Signals, ATR and fills use dividend-and-split-adjusted
  prices; the $10 screen uses the as-traded close rebuilt from split events.
- Test prices (2016-01-04 to 2026-12-17): Alpaca SIP daily, split-adjusted (signals, ATR, fills) and raw (price screen, dollar volume),
  from Stock Trader's read-only cache `/workspace/stock-trader/double7-count/{split,raw}`.
- SPY: Alpaca SIP daily, split and dividend-adjusted. Test coverage: 6,346 of 6,399 universe symbols have SIP bars;
  1,052 of 1,097 inactive symbols (96%), and 192 inactive symbols traded in P0.

## Files
`PREREG.md`, `study.py`, `screen_dev.json`, `results_test.json`, `quarters_test_*.csv`. Trade lists stay in the git-ignored data cache.

Decision is Director's.
