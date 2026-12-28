# Free delisted-stock prices + point-in-time S&P 500 membership (SS-12)

Checked live Thu Dec 24, 2026, about 12:52–1:15 PM ET. Read-only research: no trades, no repo changes, no messages.
All working files are in `/workspace/strategy-scout-research/sources/delisted/`.

## Bottom line

- **Recommended combination:** point-in-time membership from **fja05680/sp500** (MIT), plus prices from the public GitHub dataset **Johnbrick123/sp500-data**, rolling release `data`. Both download with plain `curl`, with no key or login.
- **Coverage, 2016-01-04 to 2026-12-22:** Johnbrick's membership has **1,390,950 member-days**. **99.9927%** have a close and adjusted close, and **99.9804%** have full OHLC and volume. 102 member-days have no price, and 48 labels each miss 1–5 days, almost all on the last days before an acquisition closed. Only JCI-201609 (old Johnson Controls, Jan–Sep 2016) has closes without OHLC (170 member-days, CRSP-sourced).
- **Baseline for comparison:** using only today's 503 members covers **79.99%** of 2016+ member-days. In calendar 2016 alone it covers **64.39%**, and by ticker it is 503 of 773 = 65.1%. That is where the backtester's "64%" most likely comes from.
- **Yahoo alone** (today's members plus former members whose symbol Yahoo still serves correctly) reaches about **87.8%** of 2016+ member-days. Of the 270 former-member tickers, 154 return nothing, 22 return a different company's reused symbol, and PARA returns corrupt prices.
- **Pre-2016 delistings** (LEH, BSC, Enron, WaMu, Wachovia) are in Johnbrick, but **closes only**, with no open, high, low or volume. They come from a CRSP dump posted on Kaggle. That is enough for RSI(3), which uses closes.
- **Caveat:** Johnbrick has **no license file**, and it republishes Yahoo, Tiingo, WIKI and CRSP-derived data. Treat it as fine for internal research, but its redistribution rights are unclear.

## 1. Point-in-time S&P 500 membership

| Source | Free? | Coverage | Access | License | Verdict |
|---|---|---|---|---|---|
| **fja05680/sp500** | Yes, no key | 1996-01-02 → 2026-12-21 (last commit 2026-12-23 9:33 PM ET, "Update for 2026-12-21") | `https://raw.githubusercontent.com/fja05680/sp500/master/S%26P%20500%20Ticker%20Intervals.csv` and `...S%26P%20500%20Historical%20Components.csv`; `inputs/sp500_changes.csv` has renames, reasons and sources | MIT | **Use this.** Since a Dec 2026 update it uses the tickers that traded on each day (e.g. HWP before 2002-05-06, HPQ after). |
| Wikipedia "Historical components of the S&P 500" | Yes | Change log rows dated 1976-07-01 → 2026-12-21, 418 dated rows | https://en.wikipedia.org/wiki/Historical_components_of_the_S%26P_500 (the "Selected changes" table now lives on this separate page, not on "List of S&P 500 companies") | CC BY-SA | Usable as a cross-check. It is a change log, not daily membership. It misses ticker renames, and fja's `wikipedia/wikipedia_discrepancies.md` lists confirmed Wikipedia date errors. |
| Kaggle constituent datasets | Yes, but login usually needed | Varies | e.g. "Famous Stock Index Constituents Data 2010-2025" (Apache 2.0) | Varies | Not needed. fja is more current and better documented. |

Numbers from fja: 773 distinct point-in-time tickers were members at some point from 2016-01-01 on. 503 are current members and 270 are not. 80 tickers have more than one membership interval, which matters for reused symbols: AAL was Alexander & Alexander until 1997 and is American Airlines from 2015.

## 2. Delisted-stock prices

| Source | Actually free? Limits | Delisted covered? Example checked | Dates | Adjusted? | Access / terms |
|---|---|---|---|---|---|
| **Johnbrick123/sp500-data** (GitHub release) | Yes, public, no key. prices.parquet is about 237 MB | **Yes.** LEH is filed as `LEHMQ-201203` (1995-01-03 → 2008-09-17); BSC as `BSC-200805` (→ 2008-05-30); Enron as `ENRNQ-200411` (→ 2002-01-11); WaMu as `WAMUQ-201203` (→ 2008-09-26); Wachovia as `WB-200812` (→ 2008-12-31); TWTR (Tiingo, → 2022-10-27); ATVI (Tiingo, → 2023-10-12); SIVB, FRC, CELG, MON | Prices 1968-01-02 → 2026-12-22 (rolling `data` release). Membership 1970 → 2026-12-24 | `adj_close` is split- and dividend-adjusted, computed by the repo. Raw OHLCV is also kept. Rows sourced from CRSP are close-only | https://github.com/Johnbrick123/sp500-data/releases/download/data/prices.parquet (plus `membership_intervals.parquet`, `members.parquet`, `no_trade_days.csv`, `exit_gaps.csv`). **No license file in the repo.** Built from Yahoo, Tiingo, WIKI, Kaggle and CRSP |
| Yahoo chart API | Yes, unofficial | **No.** LEH, BSC, ENRNQ, TWTR and ATVI all return HTTP 404 "No data found, symbol may be delisted" | Current symbols only | Yes (adjclose) | query1.finance.yahoo.com/v8/finance/chart/{sym}. Yahoo terms |
| Tiingo free (Starter) | Free key needed. 50 requests/hour, 1,000/day, **500 unique symbols/month**, 1 GB/month, internal use only | **Partly.** Its public `supported_tickers.csv` lists TWTR (→ 2022-10-28), ATVI (→ 2023-10-13), CELG (→ 2019-11-22), WFM (→ 2017-08-28), but **not LEH, BSC, ENRNQ or WAMUQ**. Inactive USD stocks by last-date year: 2008: 6, 2009–2015: 50–321 a year, 2016+: 475+ a year. Bankrupt names are often filed under a Q-suffix (SIVBQ, BBBYQ, MNKKQ, ENDPQ), and renamed ones under the new symbol (ABC→COR, FB→META) | 30+ years | Yes, raw and CRSP-style adjusted, plus dividend and split fields | api.tiingo.com/tiingo/daily/{t}/prices. Could not test price downloads because there is no key on the box. The ticker list itself says it includes "reserved symbols", so listing is not proof of access |
| Tiingo coverage estimate | | Matched against fja intervals: 726 of 782 membership intervals overlapping 2016+ are covered under their own ticker, which is **95.69% of member-days**. The other 56 are mostly renames that sit under a successor symbol, but some look genuinely absent or ambiguous: CAM, CCE, ESV, PCL, TE, TYC, FRC (only FRCB on PINK), AA (old Alcoa Inc.), EQR | | | `tiingo_vs_pit_2016plus.csv` |
| EODHD free | Free plan: **20 calls/day, 1 year of EOD history**. The paid plan ($19.99/mo) lists "delisted tickers" | Demo key serves only AAPL, MSFT, TSLA (and a few non-stocks). LEH, BSC, TWTR, ATVI, MON, CELG and others return 403, and so does the delisted symbol list | Free: last year only | Yes (adjusted_close) | eodhd.com/api/eod/{sym}.US. **Not usable free** |
| Alpha Vantage free | Free key, **25 requests/day** | Could not test without a key. TIME_SERIES_DAILY_ADJUSTED is marked **Premium**. LISTING_STATUS gives delisted symbol lists back to 2010, not prices | 25+ years | Adjusted daily is premium | alphavantage.co/query. Too slow, and adjusted data is paid |
| Nasdaq Data Link WIKI prices | Needs a free key. Anonymous requests get 401/403 | Includes delisted names, but **frozen at 2018-03-27** | 1962 → 2018-03-27 | Yes | Nothing after March 2018, so it can't cover 2018–2026 |
| Sharadar (Nasdaq Data Link) | Free **sample** only | Sample is limited to the 30 Dow stocks and the last 5 years. LEH, TWTR and ATVI return 403 "Exceeds free tier". The `tickers` metadata table is open to all and lists delisting status, but has no prices | Full data from 1998 (paid) | Yes | sharadar.com/sample, key `test-api-key`. **Not usable free** |
| Stooq | Free | **Could not verify.** Every CSV and bulk URL (stooq.com and stooq.pl, e.g. `leh.us`, `aapl.us`) returned a JavaScript browser-check page instead of data | ? | ? | Needs a browser to test |
| Kaggle "Huge Stock Market Dataset" (Boris Marjanovic) | Yes, downloaded without login (516 MB zip) | Only stocks trading around Nov 2017. No LEH or BSC files. TWTR, MON, CELG, AABA, SIVB and ATVI end 2017-11-10 | → 2017-11-10 | Yes, split- and dividend-adjusted | CC0. Stops in 2017 |
| Kaggle "S&P 500 stock data" (Cam Nugent) | Yes | Description says "all companies **currently** found on the S&P 500", last 5 years | → 2018 | | CC0. Survivors only |
| Kaggle "Arandkei: Historical Delisted Assets Archive" | Yes, downloaded | 20 tickers, **none** of them former S&P 500 members from 2016+ | | Adj Close filled with Close when missing | CC BY 4.0. Too small |
| Kaggle CRSP dump `meliodaz/crsp-with-mkt-ret-68-24` | Yes, downloaded without login (1.1 GB zip, 5.3 GB CSV) | **Yes, by PERMNO** (no ticker column). Lehman PERMNO 80599: 1994-05-31 → 2008-09-17. Bear Stearns 68304, Enron 23317, Wachovia 36469. Closes match Johnbrick exactly (max diff 0.0) for LEH, BSC, Enron and WB | Ends **2024-12-31** | Close (PRC) plus total return (RET) with distributions. No OHLC or volume | Labelled MIT on Kaggle, but it is CRSP data, so redistribution rights are doubtful. PERMNO 81593 (WaMu) continues to 2024 at about $96, so it was reused. Cut series at the last trade |
| Polygon / Massive free (Stocks Basic) | $0, 5 calls/min, **2 years of history** | Can't test without a key. The reference endpoint lists delisted tickers, but 2 years of bars can't cover 2016–2024 | Last 2 years | Yes | **Not usable free** for this |
| Norgate | **Paid.** 3-week trial, but the trial gives **only 2 years of history**, and the updater is a Windows program | Yes (survivorship-bias-free) | Trial: 2 years | Yes | Not usable for 2016+ on the trial |
| SEC EDGAR | Free | No daily prices at all | | | Not a price source |
| CRSP direct | Paid / university licence | Yes | | | Only through the Kaggle copy above |

## 3. Sample checks

Johnbrick samples are saved in `jb/samples/`, and CRSP extracts in `crsp_samples/`.

- LEHMQ-201203: 3,453 rows, close only. 2008-09-12 close 3.65, then 0.21, 0.30 and 0.13 on Sep 15–17. Membership ends 2008-09-17.
- BSC-200805: last close 9.33 on 2008-05-30, matching the CRSP identity file's last price of 9.33.
- TWTR: 2,259 rows of OHLCV from Tiingo, last 2022-10-27 at 53.70.
- ATVI: OHLCV from Tiingo, last 2023-10-12 at 94.42.
- SIVB: SIVB closed at 106.04 on 2023-03-13. The next trade was 2023-03-28 at 0.40, a −99.6% exit gap listed in `exit_gaps.csv`. The series continues on OTC afterwards.
- FRC: last member day 2023-05-03. The series continues on OTC to 2026.
- Ticker reuse inside Johnbrick is handled with suffixes: `STI-201912` is SunTrust, while plain `STI` is a different company from 2022. `BBBY` from 2026-07-17 is a new company, and old Bed Bath & Beyond is `BBBY-202305`.
- **Data bug in Yahoo:** Yahoo's PARA series shows closes around 101,500,000 in 2021, falling to about 2–3 in Dec 2026. Don't use it.

## 4. Coverage estimates (2016-01-04 → 2026-12-22)

| Universe / prices | Member-day coverage |
|---|---|
| Today's 503 members only (fja point-in-time member-days, 1,390,936) | 79.99% overall; 64.39% in 2016; 96.96% in 2026 |
| Yahoo: today's members + 93 former members it serves correctly | about 87.8% |
| Tiingo free, own ticker only (metadata match, prices not downloaded) | 95.69%, more with rename mapping; 500 symbols/month cap |
| **Johnbrick prices + Johnbrick membership** | **99.9927% close, 99.9804% OHLC** |

Membership cross-check: on 8 sample dates from 2016-01-04 to 2026-12-01, Johnbrick and fja have the same member counts. The differences are labels only. Johnbrick uses the latest or Yahoo symbol for renamed companies (FB→META, BK→BNY, ANTM→ELV, PARA/PSKY→SKYD, EQR→VMRK) and -YYYYMM suffixes for dead ones, while fja uses the ticker as traded that day.

## 5. Recommended setup

1. Membership: fja05680/sp500 `S&P 500 Ticker Intervals.csv` (point-in-time tickers, MIT). Alternatively use Johnbrick's `membership_intervals.parquet` from the rolling `data` release, which is current to 2026-12-24. Don't use the monthly `snapshot-2026-12` files, whose intervals still show AES and TECH as members.
2. Prices: Johnbrick rolling `prices.parquet`. Use `adj_close` for RSI(3) returns, and use `close` to sanity-check price levels.
3. Build a label crosswalk from fja point-in-time tickers to Johnbrick labels. 222 of the 270 former tickers match directly or by -YYYYMM suffix. The other 48 are renames (e.g. ANTM→ELV, BK→BNY, UTX→RTX, YHOO→AABA) that need mapping through fja `inputs/sp500_changes.csv`. If you skip fja and use Johnbrick membership directly, no crosswalk is needed.
4. Read `no_trade_days.csv` (3,019 carried-forward member-days; don't treat them as real trades) and `exit_gaps.csv` (SIVB and SBNY removals, where the exit has to be booked at the next trade).
5. Expected result: about 99.99% of 2016+ member-days priced, up from about 64% (2016 basis) or 80% (full-period basis).

## 6. Caveats

- Johnbrick is a third-party compilation with no license file. Its own README says closes and dividends for 1996–2024 were checked against CRSP, and 2025–26 against Nasdaq. Twelve companies acquired in 2025–26 rest on Tiingo alone.
- Pre-2016 delistings are close-only, with no OHLCV. Fine for RSI on closes, not for rules that need highs, lows or volume.
- The 102 missing member-days are mostly the last 1–5 days before an acquisition closed. Carry the last close or exit at the last available close, and record which you did.
- Stooq could not be tested from this box because of its JavaScript check. Tiingo, Alpha Vantage and Polygon price endpoints could not be tested because there are no API keys. Their verdicts rest on the vendors' published limits and on Tiingo's public ticker list.
- CRSP-derived data (Kaggle dump and Johnbrick's CRSP rows) carries licensing doubt even though the Kaggle copy is labelled MIT.

## Links

- fja05680/sp500: https://github.com/fja05680/sp500
- Johnbrick123/sp500-data: https://github.com/Johnbrick123/sp500-data (rolling data: https://github.com/Johnbrick123/sp500-data/releases/tag/data)
- Wikipedia historical components: https://en.wikipedia.org/wiki/Historical_components_of_the_S%26P_500
- Tiingo pricing: https://www.tiingo.com/about/pricing ; ticker list: https://apimedia.tiingo.com/docs/tiingo/daily/supported_tickers.zip
- EODHD plans: https://eodhd.com/help/plans ; delisted docs: https://eodhd.com/financial-apis/delisted-stock-companies-data-2
- Alpha Vantage docs: https://www.alphavantage.co/documentation/ ; free limit: https://www.alphavantage.co/support/
- Sharadar sample: https://sharadar.com/sample
- Massive/Polygon history by plan: https://massive.com/knowledge-base/article/how-much-historical-stock-data-does-massive-have
- Norgate trial: https://norgatedata.com/freetrial.php
- Kaggle Huge Stock Market Dataset: https://www.kaggle.com/datasets/borismarjanovic/price-volume-data-for-all-us-stocks-etfs
- Kaggle CRSP dump: https://www.kaggle.com/datasets/meliodaz/crsp-with-mkt-ret-68-24
- Kaggle Arandkei archive: https://www.kaggle.com/datasets/rodas86/arandkei-historical-delisted-assets-archive
