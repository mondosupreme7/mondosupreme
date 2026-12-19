# Results: "Lag 7" megacap 200-day mean reversion: FAIL (untestable at trade level; portfolio fallback does not beat buy-and-hold)

Paper only, simulated money, read-only data, not advice. Run Fri 2026-12-18 / Sat 2026-12-19 ET.
Pre-registration: Stock Trader's brief `paper-trading/prereg-lag7-2026-12-18.md` (written 2026-12-18 ~11 PM ET, before any return was computed).
No tuning, no variants beyond the 5 pre-declared (P0-P4). No live rule, gate or workflow changed.

## Verdict
- **P0 trade level: UNTESTABLE (insufficient sample), so FAIL against the >=150-trade bar.** 253 completed trades in all history, **99 with entry in 2016+**, 15 in Jul 2025-Nov 2026. Signal counts match the brief exactly (253 / 99; 112 clusters of entries within 60 days).
- **Fallback (a), portfolio vs equal-weight buy-and-hold of the same 7 (descriptive only): does not beat buy-and-hold.** At 0.10%/side, full period CAGR 7.7% vs 33.5%, Sharpe over T-bills 0.71 vs 0.96. Sharpe is lower in both brief halves, before 2016 and from 2016 on. Drawdown is smaller (-34% vs -77%), but CAGR does not keep pace with SPY from 2016 on (10.2% vs 13.9%) or in the second half (9.6% vs 14.5%).
- **Fallback (b), P1 point-in-time top 7 by market cap each Jan 1 (2010-2026): built, informational, same picture.** 147 completed trades (100 from 2016). CAGR 8.8% vs 16.9% for buy-and-hold of the point-in-time top 7; Sharpe 0.70 vs 0.82 (0.10%/side). P1 is a variant and cannot pass on its own.
- The trades themselves are profitable on average (+5.9% mean net per trade at 0.10%/side, 87% winners, beats random entries on the same names, p = 0.001), but the book is only ~18% invested on average, so the portfolio earns about what SPY earns with idle cash in T-bills and far less than holding the 7.
- **Survivorship / hindsight flag:** P0's universe (AAPL, MSFT, GOOGL, AMZN, NVDA, META, TSLA) is today's winners picked with hindsight. P0 results are **not evidence** of an edge, whatever they show. P1 removes that hindsight from 2010 on.

## Sources (recorded)
| Item | Source |
|---|---|
| Prices before 2016-01-04 | Yahoo Finance v8 chart API daily, full history from IPO, split-adjusted OHLC + adjclose (same source as #258/#266) |
| Prices from 2016-01-04 | Alpaca SIP daily bars, `feed=sip`, `adjustment=all` (split/raw for as-traded prices). Query end capped at 2026-12-17 because recent SIP is not permitted on this subscription |
| Splice | Alpaca series scaled so its 2016-01-04 close equals Yahoo adjclose |
| T-bills (idle cash, Sharpe) | Yahoo Finance `^IRX` (13-week T-bill yield). FRED DTB3 returned HTTP 403 |
| P1 shares outstanding | SEC EDGAR XBRL companyfacts `dei:EntityCommonStockSharesOutstanding` (point-in-time by acceptance time from EDGAR submissions); filing XBRL instances for multi-class companies (GOOGL, META, BRK, V, MA, UPS, NKE, DIS incl. predecessor CIK 1001039), where companyfacts drops per-class facts |
| P1 prices | Yahoo v8 before 2016, Alpaca SIP raw from 2016, as-traded close on the last session of the prior year |

Data checks: Yahoo vs Alpaca daily total returns on 2016+ overlap agree within 0.3% except isolated bad prints (MSFT 2020-03-18/19, TSLA 2020-12-18/21, SPY 2020-03-12..19). **Entry signals in 2016+ are identical between the spliced series and Yahoo-only for all 7 names** (no disagreements to flag).

## Rule as run (P0)
Entry at next open after 2 straight closes below the 200-day SMA of adjusted closes; exit at next open after a close >= 5% above the SMA or after 252 sessions held; one position per name; each new position takes min(1/7 of equity at the open, cash); idle cash earns T-bills; no stop, no adds. Portfolio starts 1981-09-28 (first 200-day SMA). Benchmark: equal-weight buy-and-hold of the same 7 (names included once listed), reset to equal weights at the open of the first session of January and July, same costs. SPY buy-and-hold also shown.
Costs 0.05%/side and 0.10%/side. Results below are at **0.10%/side** unless marked.

## P0 trade level (informational; R is not defined because the rule has no stop, so net % per trade is shown)
| Window | Trades | Mean net @0.05% | Mean net @0.10% | Day-clustered 95% CI @0.10% | Win rate |
|---|---|---|---|---|---|
| All (1981-2026) | 253 | +6.02% | +5.91% | [+3.90%, +7.87%] | 86.6% |
| Before 2016 | 154 | +5.18% | +5.08% | [+2.20%, +7.78%] | 84.4% |
| 2016+ | 99 | +7.32% | +7.21% | [+4.56%, +9.73%] | 89.9% |
| Half 1 (to 2011-11-21) | 126 | +4.53% | +4.43% | [+0.89%, +7.60%] | 83.3% |
| Half 2 (2011-11-22 on) | 127 | +7.49% | +7.39% | [+5.01%, +9.56%] | 89.8% |
| Jul 2025-Nov 2026 | 15 | +9.14% | +9.03% | [+6.06%, +11.77%] | 93.3% |
| After publication (entries from 2026-11-24) | 0 | - | - | - | - |

Control (a), random entries on the same names, same exit, matched count per name, 1,000 draws, 0.10%/side: P0 +5.91% vs control mean +3.05% (control 95th pct +3.95%), p = 0.001. The entry timing beats random timing on these hindsight-picked names, but the bar fails on sample size first.

## P0 portfolio vs benchmarks (descriptive fallback)
| Period | P0 CAGR | P0 max DD | P0 Sharpe | B&H 7 CAGR | B&H 7 max DD | B&H 7 Sharpe | SPY CAGR | SPY max DD | SPY Sharpe | P0 avg invested | P0 time in market |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Full 1981-2026 | 7.6% | -34.1% | 0.714 | 33.5% | -76.9% | 0.96 | 7.7% | -55.2% | 0.542 | 17.5% | 65.5% |
| Half 1 to 2011-11-21 | 6.7% | -34.1% | 0.702 | 32.4% | -76.9% | 0.881 | 4.4% | -55.2% | 0.351 | 13.8% | 61.2% |
| Half 2 2011-11-22 on | 9.6% | -33.6% | 0.752 | 35.8% | -50.1% | 1.274 | 14.5% | -33.8% | 0.906 | 24.9% | 74.3% |
| Dev before 2016 | 6.8% | -34.1% | 0.735 | 33.2% | -76.9% | 0.922 | 5.8% | -55.2% | 0.439 | 15.0% | 64.0% |
| Test 2016+ | 10.2% | -33.6% | 0.72 | 34.3% | -50.1% | 1.165 | 13.9% | -33.8% | 0.827 | 25.4% | 70.2% |
| Jul 2025-Nov 2026 | 14.5% | -9.0% | 1.186 | 18.1% | -17.5% | 0.845 | 13.9% | -11.5% | 0.998 | 26.3% | 86.6% |
| After publication 2026-11-24+ | 23.0% | -4.3% | 1.244 | -32.9% | -9.4% | -1.257 | -6.4% | -6.9% | -0.191 | 45.1% | 100.0% |

At 0.05%/side:

| Period | P0 CAGR | P0 max DD | P0 Sharpe | B&H 7 CAGR | B&H 7 Sharpe | SPY CAGR | SPY Sharpe |
|---|---|---|---|---|---|---|---|
| Full 1981-2026 | 7.7% | -34.1% | 0.721 | 33.5% | 0.961 | 7.7% | 0.542 |
| Half 1 to 2011-11-21 | 6.7% | -34.1% | 0.708 | 32.4% | 0.882 | 4.4% | 0.351 |
| Half 2 2011-11-22 on | 9.8% | -33.5% | 0.761 | 35.8% | 1.275 | 14.5% | 0.906 |
| Dev before 2016 | 6.9% | -34.1% | 0.742 | 33.3% | 0.922 | 5.8% | 0.439 |
| Test 2016+ | 10.3% | -33.5% | 0.729 | 34.3% | 1.166 | 13.9% | 0.827 |
| Jul 2025-Nov 2026 | 14.7% | -9.0% | 1.199 | 18.1% | 0.846 | 13.9% | 0.998 |
| After publication 2026-11-24+ | 23.6% | -4.3% | 1.27 | -32.9% | -1.257 | -6.4% | -0.191 |

Quarters (0.10%/side): P0 absolute return positive in 143/182 quarters, but ahead of the equal-weight buy-and-hold in only 62/182; 2016+: 35/44 positive, 14/44 ahead of buy-and-hold.

Notes: "After publication" is ~3.5 weeks (2026-11-24..2026-12-17) with 0 new entries, so it cannot confirm anything; it is logged only.
Jul 2025-Nov 2026: P0 return is positive (+21.2%), with a higher Sharpe than buy-and-hold (1.19 vs 0.85) but lower CAGR (14.5% vs 18.1%).

## Pass bar check (brief section 8 + standard bar)
| Check | Result |
|---|---|
| >= 150 test trades | FAIL: 99 trades in 2016+ (253 all history) -> trade level UNTESTABLE |
| Expectancy >= +0.2R | Not assessable: no stop, so R is undefined |
| Day-clustered 95% lower bound > 0 | Positive per trade (+3.9% all, +4.6% 2016+), informational only |
| Positive at 0.10%/side | Yes per trade, informational only |
| Portfolio fallback: Sharpe beats B&H in both halves | FAIL: half 1 0.70 vs 0.88; half 2 0.75 vs 1.27 |
| Most quarters positive | Absolute 143/182 yes; vs buy-and-hold 62/182 no |
| Jul 2025-Nov 2026 positive on its own | Yes (+21.2%), but below buy-and-hold (+26.6%) |
| Beats random-entry control, p < 0.05 | Yes, p = 0.001 (per trade) |
| DSR vs 5 logged trials | 0.9999 vs zero return; not informative against buy-and-hold |

**Overall: FAIL.** Nothing is proposed for live use.

## Pre-declared variants P2-P4 (P0 universe, informational, 0.10%/side; only P0 could pass)
| Variant | Completed trades | Since 2016 | Mean net/trade | Full CAGR | Full Sharpe | B&H 7 CAGR | B&H 7 Sharpe |
|---|---|---|---|---|---|---|---|
| P2_entry_1_close | 302 | 122 | 5.3% | 8.0% | 0.728 | 33.5% | 0.96 |
| P3_exit_10pct | 194 | 73 | 10.2% | 9.0% | 0.799 | 33.5% | 0.96 |
| P4_no_time_stop | 245 | 96 | 5.6% | 7.3% | 0.713 | 33.5% | 0.96 |

All three variants trail buy-and-hold on CAGR and Sharpe, like P0.

## P1: point-in-time top 7 by market cap each Jan 1 (fallback b, informational)
**Status: built for 2010-2026** (XBRL cover-page share counts begin in 2009, so Jan 1 2010 is the first rank that can be built point-in-time). Before 2010 P1 is not testable from free EDGAR data.

Method: candidate pool of 61 US-listed companies fixed before computing P1 (listed in `study.py`); market cap = shares outstanding from the latest 10-K/10-Q accepted before Jan 1 00:00 ET x as-traded close on the last session of the prior year, split-adjusted between the cover date and the price date. BRK uses BRK-B price with class A counted as 30 B shares before the 2010-01-21 B split and 1,500 after. Five XBRL scale errors were dropped (ORCL 2012, CRM 2011, QCOM 2011 x2, AMD 2012).
Same Lag 7 rules; a name can be entered only while it is a member that year; open positions are held to their normal exit after leaving the top 7. Benchmark: equal-weight buy-and-hold of that year's point-in-time top 7, reset each January and July.

Coverage gaps: META (pre-IPO), TSLA (2010-2011: no XBRL yet), ABBV (pre-spin), AMD (before 2010), AVGO before 2018 (predecessor CIKs not pulled). None of the missing ones was plausibly top 7 in those years (TSLA 2010-11, AVGO before 2018). Visa class B/C shares are counted 1:1 although they convert at varying ratios; V is never in the top 7 in these ranks (best: 9th). Ranks 7 vs 8 are close in several years (1.2%-3.4% apart in 2010, 2011, 2013, 2014, 2015, 2018, 2023, 2024), so small cap errors could swap a borderline member.

Membership by Jan 1:

- 2010: XOM, MSFT, WMT, GOOGL, AAPL, JNJ, PG
- 2011: XOM, AAPL, MSFT, BRK, GE, WMT, GOOGL
- 2012: XOM, AAPL, MSFT, IBM, CVX, GOOGL, WMT
- 2013: AAPL, XOM, GOOGL, WMT, MSFT, BRK, GE
- 2014: AAPL, XOM, GOOGL, MSFT, BRK, GE, JNJ
- 2015: AAPL, XOM, MSFT, BRK, GOOGL, JNJ, WFC
- 2016: AAPL, GOOGL, MSFT, BRK, XOM, AMZN, GE
- 2017: AAPL, GOOGL, MSFT, BRK, XOM, AMZN, META
- 2018: AAPL, GOOGL, MSFT, AMZN, META, BRK, JNJ
- 2019: MSFT, AAPL, AMZN, GOOGL, BRK, META, JNJ
- 2020: AAPL, MSFT, GOOGL, AMZN, META, BRK, JPM
- 2021: AAPL, MSFT, AMZN, GOOGL, META, TSLA, BRK
- 2022: AAPL, MSFT, GOOGL, AMZN, TSLA, META, NVDA
- 2023: AAPL, MSFT, GOOGL, AMZN, BRK, UNH, JNJ
- 2024: AAPL, MSFT, GOOGL, AMZN, NVDA, META, TSLA
- 2025: AAPL, NVDA, MSFT, GOOGL, AMZN, META, TSLA
- 2026: NVDA, AAPL, GOOGL, MSFT, AMZN, META, AVGO

P1 trades: 147 completed, 100 from 2016. Mean net/trade 6.7% at 0.10%/side, day-clustered CI [4.8%, 8.5%]; 2016+: 7.2%. Random-entry control on eligible member-years: control mean 2.6%, p = 0.001. Below 150 trades, so untestable at trade level too.

| Period | P1 CAGR | P1 max DD | P1 Sharpe | PIT B&H CAGR | PIT B&H max DD | PIT B&H Sharpe | SPY CAGR | SPY Sharpe | P1 avg invested |
|---|---|---|---|---|---|---|---|---|---|
| Full 2010-2026 | 8.8% | -33.6% | 0.703 | 16.9% | -49.7% | 0.817 | 13.4% | 0.827 | 31.6% |
| Dev 2010-2015 | 6.4% | -8.3% | 0.781 | 13.3% | -14.5% | 0.899 | 12.6% | 0.829 | 33.1% |
| Test 2016+ | 10.1% | -33.6% | 0.709 | 18.9% | -49.7% | 0.815 | 13.9% | 0.827 | 30.7% |
| Jul 2025-Nov 2026 | 12.5% | -11.2% | 1.112 | 18.5% | -17.9% | 0.866 | 13.9% | 0.998 | 24.1% |
| After publication 2026-11-24+ | 44.7% | -4.3% | 1.74 | 9.6% | -7.3% | 0.431 | -6.4% | -0.191 | 49.0% |
| (0.05%/side) | | | | | | | | | |
| Full 2010-2026 | 8.9% | -33.5% | 0.713 | 16.9% | -49.7% | 0.818 | 13.4% | 0.827 | 31.6% |
| Dev 2010-2015 | 6.5% | -8.3% | 0.794 | 13.4% | -14.5% | 0.9 | 12.6% | 0.829 | 33.1% |
| Test 2016+ | 10.3% | -33.5% | 0.718 | 18.9% | -49.7% | 0.816 | 13.9% | 0.827 | 30.7% |
| Jul 2025-Nov 2026 | 12.7% | -11.2% | 1.126 | 18.5% | -17.9% | 0.867 | 13.9% | 0.998 | 24.1% |
| After publication 2026-11-24+ | 45.0% | -4.3% | 1.749 | 9.6% | -7.3% | 0.431 | -6.4% | -0.191 | 49.1% |

P1 quarters (0.10%/side): positive in 52/68 quarters; ahead of its point-in-time buy-and-hold in 25/68.

## Files
- `study.py`: the single documented pipeline (`fetch`, `run`). Data cache lives outside the repo (`LAG7_DATA`, default `/workspace/lag7/data`).
- `results/results.json`: all numbers. `results/p0_trades.csv`, `results/p1_trades.csv`, `results/*_quarters_*.csv`, `results/*_equity_curves*.csv`.

