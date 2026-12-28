# C-suite insider buying screen — 2026-12-24 (working notes)

Run: Thu Dec 24, 2026, ~12:35–12:45 PM ET. Analysis only; no trades, no repo changes.

## Method
- Candidate source: openinsider.com screener, transaction type P only, filings in the last 31 days, all pages (1,563 P rows; 1,378 with trade date >= 2026-11-24; 597 tickers). Raw: screens/insider-csuite/oi_all.csv, oi_all_*.html
- Window: trade dates Nov 24 – Dec 24, 2026. Trades dated before Nov 24 but filed late were excluded (e.g. MTDR CEO 3,000 sh on Nov 23).
- C-suite = officer title containing CEO / CFO / COO (incl. "Chief Executive/Financial/Operations Officer", co-CEO, interim CEO). President-only, directors, GC, CAO, 10% holders do not count.
- Every candidate filing downloaded as raw Form 4 XML from EDGAR (screens/insider-csuite/filings/), parsed for transaction codes, security title, direct/indirect, aff10b5One checkbox and footnotes (filings_parsed.json, verify_detail.txt).
- EDGAR latest Form 4 at check time: Dec 23, 2026 9:57 PM ET. No Dec 24 filings yet.
- Prices: Yahoo Finance via yfinance, intraday during the Dec 24 half-day session (~12:35–12:40 PM ET). Cross-check of market cap: stockanalysis.com.

## Two-or-more C-suite buyers, combined > $250K (before 52w / liquidity filters)
| Ticker | C-suite buyers | Combined open-market P | 52w high | % below | Mkt cap | ADV | Outcome |
|---|---|---|---|---|---|---|---|
| JUSH | CEO + CFO | $324,708 open market (the $10.0M CEO "P" on Dec 16 was a private unit placement, excluded) | 0.716 | -66.9% | $56M | ~0.33M | Excluded: liquidity, OTCQX |
| GLXY | CEO + CFO | $7,244,824 | 36.10 | -70.4% | $4.12B | ~8.6M | QUALIFIES |
| CLF | CEO + CFO | $2,727,785 | 15.35 | -11.2% | $7.8B | ~20M | Fails 15% drawdown |
| DEI | CEO + COO | $1,999,470 | 12.97 | -22.7% | $2.02–2.06B | ~2.3M | QUALIFIES (mcap borderline; common-only ~$1.68B) |
| BORR | CFO + COO | $0 qualifying (both "P" rows were cashless option exercises, footnote says so; M and S on same filing) | 6.655 | -27.5% | $1.5B | ~9.5M | Excluded: not open-market |
| MTDR | CEO + COO | $1,075,076 | 66.84 | -32.1% | $5.62B | ~1.6M | QUALIFIES |
| TROX | CEO + CFO | $436,055 | 10.59 | -82.0% | $304M | ~3.5M | Excluded: mcap < $2B |
| REI | CEO + CFO + COO | $287,246 | 2.00 | -52.1% | $249M | ~3.3M | Excluded: mcap < $2B |
| BHR | CEO + CFO | $278,825 incl. preferred; common only $113,034 | 3.19 | -41.8% | $136M | ~0.84M | Excluded: liquidity; common-only also < $250K |

## Near misses (two C-suite buyers but combined <= $250K)
IE $216,442 (CEO+CFO); UEC $177,000 (CEO+CFO; mcap $2.94B); LFMD $138,554; SRTA $124,697 (two co-CEOs, one also CFO); NBBK $118,594 (-12.6% from high); CNTN $112,369; NRGV $100,695; plus smaller: DLHC, OXBR, OSTX, CLNE, DAKT, GPRE, ASYS, VTIX, HYNE, LOVE, UBCP, CULP, MBBC, THM, EMYB, TSM, KTTA, BRNX, FLYX, PESI, AWRE, ADMQ, EONR, KWY.

## Other exclusions checked
- LIS: CEO + President, 41,000 sh @ $6.00 each on Dec 17 — footnote: purchased in the IPO, not open market; President is not CEO/CFO/COO.
- XZO: CFO + President + GC at $13.94 on Dec 18 — President is not CEO/CFO/COO (only one qualifying exec).
- JUSH CEO Dec 16: 23,809,524 sh + 11,904,762 warrants bought as units at $0.42 in a private placement (indirect via Serpentine Capital Management III LLC).

## Single C-suite buyer >= $250K, liquid (mcap > $2B, ADV > 1M), >= 15% below high — near misses (OpenInsider figures, not re-verified on filings)
TEAM CEO $36.28M (-44.1%); MCHP CEO $1.98M (-34.8%); CGON CEO $1.71M (-20.2%); FIVN CEO $1.50M (-31.0%); SF CEO $1.00M (-26.2%); BULL CEO $0.78M (-61.0%); GLNG CEO $0.68M (-18.9%).

## Verified trades
GLXY (avg cost $10.0623 on 720,000 sh)
- Novogratz (CEO), via Galaxy Group Funding ECI U LLC: 11/25 86,913 @ 10.994 = $955,521.52 — https://www.sec.gov/Archives/edgar/data/1859392/000138061526000018/wk-form4_1795644877.xml
- Novogratz: 12/07 202,000 @ 9.92 = $2,003,840.00 — https://www.sec.gov/Archives/edgar/data/1859392/000138061526000022/wk-form4_1796688582.xml
- Novogratz: 12/08 406,087 @ 9.892 = $4,017,012.60 — https://www.sec.gov/Archives/edgar/data/1859392/000138061526000025/wk-form4_1796763761.xml
- Paquette (CFO): 11/25 25,000 @ 10.738 = $268,450.00 — https://www.sec.gov/Archives/edgar/data/1859392/000205299426000005/wk-form4_1795644784.xml
DEI (avg $9.13)
- Kaplan (Chairman & CEO): 12/08 109,500 @ 9.13 = $999,735 — https://www.sec.gov/Archives/edgar/data/1364250/000137840526000007/wk-form4_1796850718.xml
- Panzer (President & COO): 12/08 109,500 @ 9.13 = $999,735 — https://www.sec.gov/Archives/edgar/data/1364250/000137840426000005/wk-form4_1796850761.xml
MTDR (avg $44.7575 on 24,020 sh)
- Foran (Chairman & CEO): 12/01 2,270 @ 50.69 = $115,066.30 — https://www.sec.gov/Archives/edgar/data/1520006/000154065526000040/wk-form4_1796247174.xml
- Foran: 12/09 2,000 @ 47.74 = $95,480.00 — https://www.sec.gov/Archives/edgar/data/1520006/000154065526000043/wk-form4_1796906175.xml
- Foran: 12/10 2,500 @ 47.28 = $118,200.00 and 12/11 12,000 @ 43.62 = $523,440.00 — https://www.sec.gov/Archives/edgar/data/1520006/000154065526000045/wk-form4_1797252335.xml
- Foran: 12/14 2,500 @ 42.59 = $106,475.00 and 12/15 2,000 @ 42.00 = $84,000.00 — https://www.sec.gov/Archives/edgar/data/1520006/000154065526000047/wk-form4_1797424386.xml
- Stetson (EVP & COO): 12/11 750 @ 43.22 = $32,415.00 — https://www.sec.gov/Archives/edgar/data/1520006/000202028926000011/wk-form4_1797338155.xml
All of the above: code P, aff10b5One = 0, no 10b5-1 / trading-plan language in footnotes.

## Metrics snapshot (metrics_final.txt)
See file. Catalysts: GLXY Q3 profit $323M + $200M buyback (Oct 27), BitGo $100M ruling (Dec 21/22); DEI dividend cut $0.19 -> $0.10 (Dec 3), 52w low Dec 4; MTDR Q3 beat (Nov 3), -7.1% Dec 11 on oil drop.
Macro: BTC ~$49.7K (3M -38.9%), WTI ~$81.16 (3M -12.2%), 10y ~5.03%.
