# Value-quality screen, working notes (Dec 24, 2026)

Analysis only. No trading, no repo changes. Working folder: /workspace/strategy-scout-research/screens/vq/

## Criteria
- US-listed, market cap $5B-$100B (also > $2B per format change)
- Forward P/E < 18
- FCF yield (TTM FCF / market cap) > 5%
- ROIC > 15%
- Revenue YoY > 0 in each of the last 3 reported quarters
- Average daily volume > 1M shares (format change)
- Rank passing names by FCF yield, keep top 5; flag recent buyback authorizations

## Method
1. Finviz screener (Dec 24, ~12:34 PM ET), views 111/121/161/171. Pre-filter: cap_mid + cap_large, forward P/E < 20 (fa_fpe_u20; no "under 18" option), ROIC > 10% (fa_roi_o10), P/FCF < 25 (fa_pfcf_u25). Wide net = 196 names; 173 inside $5B-$100B. The wider cutoffs leave room for source differences.
2. stockanalysis.com for each of the 173: quarterly income statement (revenue), quarterly cash-flow statement (FCF), statistics (forward P/E, FCF yield, TTM FCF, ROIC, 20-day avg volume), overview (market cap, earnings date).
3. SEC EDGAR XBRL company facts + filings for the top 5 and nearby names: quarterly revenue (Q4 derived as FY minus 9M), quarterly OCF and capex (derived from cumulative YTD), buyback language in 10-Q/8-K, earnings release exhibits.
4. Prices: Yahoo Finance chart API (query2), daily, 2y. Intraday snapshot ~12:37-12:39 PM ET Dec 24 (half-day session, closes 1:00 PM ET). SMAs computed from daily closes with today's intraday price as the last close. Cross-checked against Finviz quote pages (SMA % distances) and stockanalysis history (last 50 sessions).
5. RS vs SPY: 1M = 21 trading days (since Nov 24 close), 3M = 63 trading days (since Sep 25 close). SPY: 1M +2.88%, 3M -4.13%.

## ROIC definitions
- Finviz help: "ROIC = Net Income / Invested Capital".
- stockanalysis.com does not publish its ROIC formula on the statistics or ratios pages. Its figures differ from Finviz (e.g. DINO 31.86% vs 23.54%), so the definitions differ.
- Screen rule used: passes ROIC if SA ROIC > 15%. Where SA is missing, Finviz is used. Names where the two sources straddle 15% are listed below.

## Screen result
51 of 173 in-band names passed all filters (pass list in vq/screen_merged.json, table in vq/passtable.txt).

Top 5 by stockanalysis FCF yield:
| # | Ticker | Mkt cap | Fwd P/E SA / FV | FCF yield SA / FV | TTM FCF SA | ROIC SA / FV | Rev YoY Q-1 / Q-2 / Q-3 | Avg vol 20d |
|---|---|---|---|---|---|---|---|---|
| 1 | DINO | $15.19B | 4.82 / 5.96 | 21.55% / 21.53% | $3.27B | 31.86% / 23.54% | +49.73 / +53.15 / +11.82 | 2.41M |
| 2 | MPC | $99.63B | 6.12 / 7.65 | 20.86% / 20.92% | $20.84B | 30.48% / 25.63% | +60.94 / +53.71 / +8.77 | 2.81M |
| 3 | HIG | $34.52B | 9.75 / 9.53 | 20.17% / 20.13% | $6.95B | 19.54% / 19.82% | +3.90 / +8.11 / +6.02 | 1.71M |
| 4 | ALL | $65.26B | 8.86 / 9.18 | 19.72% / 19.52% | $12.73B | 31.84% / 29.24% | +0.54 / +11.80 / +2.97 | 1.80M |
| 5 | GDDY | $11.99B | 11.68 / 11.19 | 14.90% / 13.64% | $1.74B | 27.42% / 26.07% | +6.09 / +6.57 / +6.11 | 3.07M |

EDGAR cross-check, TTM FCF (OCF minus capex, last 4 quarters to Sep 30, 2026): DINO $3,271M, MPC $20,842M, ALL $12,734M, GDDY $1,743.8M. HIG: EDGAR gives $7,031M because Q3 capex isn't tagged separately; SA shows $6.95B.
EDGAR revenue YoY, last 3 quarters: DINO +49.73/+53.15/+11.82; MPC +60.97/+53.83/+8.51 (contract-revenue tag, small definition gap vs SA); HIG +3.94/+8.14/+6.11 (total revenues tag); ALL +0.54/+11.80/+2.97; GDDY +6.05/+6.60/+6.08.

## Buybacks
- DINO: new $1.5B program authorized Aug 26, 2026 (8-K filed Aug 26, 2026), replacing the May 2024 $1.0B program. ~$493M remained after the Nov 3, 2026 repurchase from REH Advisors (8-K filed Nov 5, 2026).
- MPC: additional $5.0B authorization announced Nov 3, 2026 (Q3 10-Q filed Nov 3, 2026), on top of the $5.0B authorization announced May 5, 2026, of which $3.12B remained at Sep 30, 2026.
- HIG: $4.2B authorization approved July 2026, effective Aug 1, 2026 to Dec 31, 2028 (Q2 10-Q filed Jul 23, 2026; Q3 10-Q filed Oct 26, 2026). $4.37B remained across both programs at Sep 30, 2026.
- ALL: new $5B program announced Dec 17, 2026 (company press release, Allstate Newsroom), effective when the existing $4B program (authorized Feb 4, 2026) is completed, expected December 2026; runs through Dec 31, 2028. $1.35B remained on the $4B program at Sep 30, 2026 (Q3 10-Q).
- GDDY: April 2025 board approval of up to $3.0B through end of 2027 (Q3 10-Q filed Oct 30, 2026); $854.2M remained at Sep 30, 2026. Dec 2026: $750M concurrent repurchase of 7,464,840 shares at $100.47 funded by the $2.53B convertible notes (8-K filed Dec 11, 2026).

## Technicals (intraday ~12:39 PM ET Dec 24, 2026)
See vq/tech.json. ATR14 / RSI14 computed from daily bars: DINO 2.94 / 46.6; MPC 11.59 / 48.5; HIG 2.30 / 46.6; ALL 5.70 / 55.7; GDDY 3.77 / 53.9.

## Near misses
- PBR / PBR-A: market cap $101.1B / $101.3B, over the $100B cap. FCF yield ~19.8%.
- EQH: FCF yield 18.96%, revenue YoY -29.59% (Q2) and -7.56% (Q1).
- SQM: FCF yield 17.84%, 20d avg volume 917K < 1M.
- AMP: FCF yield 17.48%, avg volume 553K < 1M; SA ROIC 3.18% vs Finviz 38.18%.
- ACGL: FCF yield 16.97%, revenue YoY negative all 3 quarters (-8.89/-10.45/-3.25).
- CVE: FCF yield 15.32%, Q1 2026 revenue YoY -7.09%.
- APA: FCF yield 14.93%, Q1 2026 revenue YoY -11.88%.
- FIS: FCF yield 21.6%, ROIC 8.06% SA / 11.05% FV.
- MET: FCF yield 25.87% FV, SA FCF n/a; ROIC 7.25% / 11.69%.
- Next passers below GDDY: EXPE 13.49%, PYPL 13.19%, GFI 13.17%, ADBE 13.01%.

## Caveat on insurer FCF
HIG and ALL FCF = operating cash flow minus capex. For insurers, operating cash flow includes premium float, so FCF yield overstates owner cash generation relative to industrial companies.
