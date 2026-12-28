# Dividend growth screen with FCF coverage: working notes (Dec 24, 2026)

Analysis only. No trading, no repo changes.

## Criteria
- US Dividend Aristocrat (25+ yrs) or Contender/Champion with 10+ consecutive years of dividend increases
- Payout ratio < 60% (EPS-based, stockanalysis "Payout Ratio"); FCF-based payout = TTM dividends / TTM FCF where FCF > 0
- Dividend yield 3% to 6%
- Added by the owner's format change: market cap > $2B and average daily volume > 1M shares
- For every passer: TTM FCF (operating cash flow minus capex) vs TTM common dividends paid; flag if FCF < dividends

## Sources (fetched Dec 24, 2026, ~12:34-12:56 PM ET)
- Aristocrats: https://stockanalysis.com/list/dividend-aristocrats/ (69 names, saved sources/aristocrats_stockanalysis_2026-12-24.csv)
- Champions (25+ yrs): Dividend Growth Investor 2026 list xlsx https://mcusercontent.com/3ac5a512537f3f8059c2cf8fe/files/1310d132-8c77-bdbd-d0e5-5b1c86a013e2/2026_Dividend_Champions.01.xlsx (early-2026 snapshot; yields stale, used only for membership/years)
- Contenders (10-24 yrs): https://www.dividendstocks.com/tools/dividend-contenders-list/ (pulled by sector and market-cap slice; 272 names, sources/contenders_all.csv)
- Per-ticker data: stockanalysis.com/stocks/<t>/statistics, /financials/cash-flow-statement/?p=quarterly, /financials/income-statement/?p=quarterly, /dividend/ (saved in sources/div/)
- SEC XBRL companyfacts (data.sec.gov/api/xbrl/companyfacts) for cross-check of OCF, capex, dividends (sources/div/sec/)
- Prices/volume/SMAs: Yahoo Finance daily bars via yfinance (2y), pulled ~12:55 PM ET Dec 24 during the half-day session (closes 1:00 PM ET), so today's bar is intraday
- KMB Q3 2026 release (SEC 8-K Ex. 99.1): discontinued-operations gain $1,395M, $4.18/sh; Kenvue deal closed Nov 2, 2026
- GPC Q3 2026 release (PR Newswire Oct 20, 2026): adjusted EPS guide $7.50-$7.75

## Method
- TTM = last 4 reported fiscal quarters from stockanalysis quarterly cash-flow statement. FCF = OCF + capex (capex stored negative).
- Dividends = "Common Dividends Paid"; where blank, "Total Dividends Paid" (FITB total includes preferred).
- PRU, PNC, RF do not report a separate capex line -> FCF shown as OCF only (upper bound), noted.
- ADV: stockanalysis 20-day average; checked against 50-day average from Yahoo.
- SMAs: simple averages of daily closes including today's intraday bar. RS = stock return minus SPY return (SPY +2.85% 1M/21 sessions, -4.16% 3M/63 sessions).

## Universe result
32 passers (31 + EIX, which I first missed and added on review). Full table in the report.

FCF coverage flags (TTM FCF < TTM dividends):
- RF: OCF $902M vs common dividends $919M (capex not reported) -> FAIL, 0.98x
- DKS: FCF $372.1M vs $442.7M -> FAIL, 0.84x
- ADM: FCF $346M vs $1,008M -> FAIL, 0.34x
- SRE: FCF -$4,869M vs $1,653M -> FAIL
- ED: FCF -$1,050M vs $1,235M -> FAIL
- LNT: FCF -$1,463M vs $543M -> FAIL
- EIX: FCF -$132M vs $1,332M -> FAIL

Payout-quality caveats (reported GAAP payout < 60% but inflated by one-time gains):
- KMB: Q3 2026 discontinued-operations gain $1,395M ($4.18/sh). TTM continuing-ops earnings $1,780M vs dividends $1,686M -> ~95% continuing payout.
- MDT: Q2 FY27 gain on sale of stock in subsidiary/deconsolidation ~$1,983M (~$1.55/sh). Ex-gain TTM EPS ~ $3.65 vs DPS $2.88 -> ~79%.
- MKC: Q1 2026 equity-investment income $886M (~$3.0/sh). Ex-gain TTM EPS ~ $2.56 vs DPS $2.04 -> ~80%.

## Near misses / exclusions
- GPC: GAAP payout 1,906% (Q4 2025 other unusual items -$983.9M); adjusted EPS guide $7.50-$7.75 -> adjusted payout ~55-57%. TTM FCF $762.8M vs dividends $577.7M (1.32x).
- SON: GAAP loss (Q3 2026 goodwill impairment $828.9M), payout n/a; ADV20 0.97M (50d 1.19M). FCF $351.2M vs $211.5M.
- PII: GAAP loss, payout n/a; ADV < 1M.
- WLK: GAAP loss, payout n/a; FCF $12M vs dividends $273M.
- SWK 60.27%, BF.B 60.48%, QSR 60.67%, EMN 62.61% (yield 6.08% too): payout just over 60%.
- HRL: yield 6.29% > 6%, payout 128%.
- CMCSA: yield 4.83%, payout 42.07%, but stockanalysis shows 7 growth years and the quarterly dividend has been flat at $0.330 since Apr 2025 (dividendstocks list says 18).
- Liquidity fails (ADV < 1M) despite otherwise passing: WSBC, SR, NJR, INGR, CBU, INDB, CFR, SNA, WLY, TOWN, OTTR, NBTB.
- Size fails (< $2B): TRN, FRME, HMN, JJSF, STBA and smaller banks.
- Non-US: CNQ, MFC (Canada) excluded.
- AES: acquired by GIP/EQT consortium (closed ~Dec 2, 2026), delisted.
- Yield just under 3%: CBT 2.99%, NEE 2.97%, XEL 2.96%, TGT 2.92%, SYY 2.80%.
- Yield/payout fails, high yield: MO 5.75%/91.7%, UPS 5.69%/126%, VZ 5.51%/72%, O 5.45%/224%, NKE 4.94%/86%, CLX 4.71%/90%, PEP 4.19%/74.5%, BEN 4.31%/69%.

# Dividend growth screen (10+ yrs, payout < 60%, yield 3–6%, market cap > $2B, ADV > 1M): trade cards, Dec 24, 2026

Prices are intraday, pulled about 12:55 PM ET during the Dec 24 half-day session. SMAs are simple averages of daily closes, including today's bar. 1M = 21 sessions, 3M = 63 sessions. RS = stock return minus SPY (SPY +2.85% over 1M, −4.16% over 3M). Fundamentals come from stockanalysis.com statistics and quarterly cash-flow pages. TTM is the last 4 reported quarters.

## Summary table (sorted by yield)

| # | Ticker | Mkt cap | ADV20 (sh) | Yrs raised | Yield | Payout (EPS) | Payout (FCF) | TTM FCF $M | TTM dividends $M | Coverage | FCF flag |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | EIX | $24.9B | 3.34M | 10 (23 per co.) | 5.74% | 39.57% | n/a | −132 | 1,332 | −0.10x | **FLAG: fails** |
| 2 | TROW | $20.3B | 1.85M | 40 | 5.46% | 52.69% | 69.40% | 1,598 | 1,141 | 1.40x | ok |
| 3 | PRU | $38.3B | 1.86M | 17 | 5.01% | 51.01% | n/a | 10,606 OCF* | 1,954 | 5.43x* | ok on OCF |
| 4 | KMB | $63.0B | 9.69M | 54 | 4.99% | 51.74% (cont. ~95%) | 161.63% | 1,944 | 1,686 | 1.15x | ok, thin; payout caveat |
| 5 | AUB | $4.6B | 1.35M | 15 | 4.89% | 43.68% | 40.79% | 549 | 211 | 2.60x | ok |
| 6 | RF | $20.9B | 12.26M | 13 | 4.88% | 47.08% | n/a | 902 OCF* | 919 | 0.98x* | **FLAG: fails on OCF** |
| 7 | DOX | $4.8B | 1.63M | 13 | 4.82% | 48.63% | 41.43% | 562 | 234 | 2.41x | ok |
| 8 | SFNC | $2.6B | 2.28M | 14 | 4.80% | 48.08% | 38.29% | 324 | 124 | 2.61x | ok |
| 9 | BMY | $115.2B | 15.62M | 19 | 4.51% | 56.28% | 55.91% | 9,286 | 5,119 | 1.81x | ok |
| 10 | OZK | $4.8B | 1.53M | 28 | 4.44% | 32.83% | 25.31% | 809 | 206 | 3.94x | ok |
| 11 | MKC | $12.9B | 5.11M | 39 | 4.25% | 36.89% (ex-gain ~80%) | 59.28% | 926 | 508 | 1.82x | ok; payout caveat |
| 12 | BBY | $19.3B | 3.19M | 21 | 4.15% | 54.73% | 37.62% | 2,130 | 805 | 2.65x | ok |
| 13 | PB | $7.5B | 1.11M (50d 0.98M) | 18 | 4.09% | 46.88% | 43.41% | 706 | 249 | 2.84x | ok |
| 14 | FAF | $6.1B | 1.06M | 15 | 4.07% | 34.40% | 30.92% | 806 | 168 | 4.79x | ok |
| 15 | DKS | $10.6B | 2.20M | 11 | 3.94% | 48.34% | 111.87% | 372 | 443 | 0.84x | **FLAG: fails** |
| 16 | PNC | $80.7B | 2.27M | 15 | 3.94% | 42.59% | n/a | 7,897 OCF* | 2,872 | 2.75x* | ok on OCF |
| 17 | ASB | $4.8B | 1.92M | 14 | 3.86% | 34.57% | 21.52% | 853 | 171 | 4.98x | ok |
| 18 | HPQ | $29.4B | 12.76M | 10 | 3.73% | 47.33% | 34.49% | 3,185 | 1,095 | 2.91x | ok |
| 19 | UBSI | $5.6B | 1.11M (50d 0.96M) | 37 | 3.65% | 41.29% | 37.08% | 550 | 212 | 2.60x | ok |
| 20 | HOMB | $5.1B | 1.76M | 12 | 3.57% | 37.65% | 36.62% | 478 | 171 | 2.80x | ok |
| 21 | FITB | $42.8B | 7.04M | 15 | 3.55% | 57.86% | 57.05% | 2,775 | 1,410† | 1.97x | ok |
| 22 | FFIN | $3.6B | 1.49M | 15 | 3.47% | 43.57% | 36.86% | 328 | 113 | 2.89x | ok |
| 23 | ZION | $8.2B | 2.01M | 13 | 3.40% | 23.56% | 13.08% | 2,127 | 272 | 7.82x | ok |
| 24 | CVX | $409.5B | 7.98M | 39 | 3.39% | 52.27% | 40.77% | 34,074 | 13,916 | 2.45x | ok |
| 25 | ADM | $29.5B | 3.81M | 53 | 3.35% | 40.62% | 286.10% | 346 | 1,008 | 0.34x | **FLAG: fails** |
| 26 | SRE | $51.9B | 5.32M | 15 | 3.32% | 56.30% | n/a | −4,869 | 1,653 | −2.95x | **FLAG: fails** |
| 27 | MDT | $115.5B | 9.11M | 50 | 3.06% | 55.46% (ex-gain ~79%) | 50.41% | 7,006 | 3,661 | 1.91x | ok; payout caveat |
| 28 | DLB | $4.7B | 1.13M | 11 | 3.05% | 57.78% | 40.19% | 360 | 136 | 2.64x | ok |
| 29 | ACN | $132.6B | 6.06M | 10 (20 per dividendstocks) | 3.04% | 48.61% | 37.02% | 10,896 | 3,984 | 2.73x | ok |
| 30 | ED | $43.7B | 2.31M | 53 | 3.02% | 56.80% | n/a | −1,050 | 1,235 | −0.85x | **FLAG: fails** |
| 31 | LNT | $18.5B | 2.44M | 22 | 3.01% | 59.56% | n/a | −1,463 | 543 | −2.69x | **FLAG: fails** |
| 32 | SSB | $8.6B | 1.02M (50d 0.87M) | 14 | 3.00% | 28.09% | 17.04% | 1,498 | 241 | 6.21x | ok |

\* PRU, RF and PNC don't report capex separately, so FCF is shown as operating cash flow only, which is an upper bound.
† FITB's "Common Dividends Paid" row is blank, so total dividends paid is used (includes preferred).
FCF payout is the stockanalysis figure (FCF per share basis); n/a where stockanalysis reports none, including negative-FCF names.
TTM ends Sep 30, 2026, except BBY, DKS and HPQ (Oct 31), MDT (Oct 30), DLB (Sep 25), MKC (Aug 31) and ACN (Nov 30).
ADV is the 20-day average from stockanalysis. PB, UBSI and SSB pass on ADV20 but are under 1M on the 50-day average.

**7 of 32 fail FCF coverage: EIX, RF, DKS, ADM, SRE, ED, LNT.**

Momentum at a glance: only HPQ, EIX and DOX have positive RS vs SPY over 1M. The banks sold off hard in December: US bank ETFs KBE and KRE fell as much as 12.7% this month on CRE loan stress and seven 2026 bank failures.

---

## Trade cards (same order as the table)

### 1. EIX: Edison International (5.74%, FLAG: FCF fails)
**1. Momentum & Trend Profile.** Price $64.71. SMA20 $63.39 (above), SMA50 $61.18 (above), SMA200 $66.83 (below). 1M +4.00%, RS vs SPY +1.15 pts. 3M +22.91%, RS +27.06 pts. Recovering off the Sep 29 52-week low of $51.10 but still under the 200-day.
**2. The Catalyst.** Dividend raised 6% to $0.93/qtr, the company's 23rd consecutive annual increase (stockanalysis counts 10). Steven Powell named next CEO. Morgan Stanley raised its target to $69, Truist to $66 and JPMorgan to $64. Q3 EPS was $1.87 vs $2.16 a year ago. TTM FCF is −$132M against $1,332M of dividends.
**3. Trade Setup.** Entry: pullback to $61–63 (SMA20/SMA50 zone); the Dec 14 swing low is $60.60. Stop: daily close below $60.50. Target: $66.83 (200-day), then $75.30 (Aug 28 swing high).
**4. Event Risk.** Ex-dividend Jan 7, 2027 ($0.93). Q4 earnings date not posted (last report Oct 29, 2026). The SCE wildfire claim deadline is Dec 31, 2026, an Eaton Fire liability headline risk.

### 2. TROW: T. Rowe Price (5.46%, FCF 1.40x)
**1. Momentum & Trend Profile.** Price $95.18. Below SMA20 $98.65, SMA50 $102.86 and SMA200 $104.65. 1M −7.67%, RS −10.52 pts. 3M −9.79%, RS −5.63 pts. Downtrend.
**2. The Catalyst.** Q3 revenue $2,005M vs $1,894M a year ago, but EPS $2.79 vs $2.87. November AUM $1.79T, down from $1.83T in October. Mizuho initiated at Underperform. FCF covers the dividend 1.40x.
**3. Trade Setup.** Wait for a reclaim of the 20-day. Entry: $95–98 on a hold of the Dec 16 low, or on a close above $98.65. Stop: daily close below $89.50 (Dec 16 low). Target: $102.86 (50-day), then $107.01 (Oct 2 swing high).
**4. Event Risk.** Earnings Feb 3, 2027. Last ex-dividend Dec 16, 2026; the next one is not yet declared. December AUM update in early January.

### 3. PRU: Prudential Financial (5.01%, OCF 5.43x)
**1. Momentum & Trend Profile.** Price $111.35. Below SMA20 $112.98 and SMA50 $116.64, just above SMA200 $111.08. 1M −6.54%, RS −9.39 pts. 3M −6.79%, RS −2.63 pts.
**2. The Catalyst.** Q3 EPS $3.96 vs $4.01 a year ago. 17 years of increases. Capex isn't reported separately; OCF covers dividends 5.43x.
**3. Trade Setup.** Entry: $108–111 on a retest of the 200-day. Stop: daily close below $102.62 (Dec 16 low). Target: $116.64 (50-day), then $122.87 (Nov 27 swing high).
**4. Event Risk.** Earnings Feb 2, 2027. Last ex-dividend Nov 24, 2026; the next is not yet declared.

### 4. KMB: Kimberly-Clark (4.99%, FCF 1.15x, payout caveat)
**1. Momentum & Trend Profile.** Price $103.22. Below SMA20 $105.50 and SMA50 $107.21, just below SMA200 $103.44. 1M −5.04%, RS −7.89 pts. 3M +4.87%, RS +9.02 pts.
**2. The Catalyst.** The Kenvue acquisition closed Nov 2, 2026, and the share count went from about 333M to 613.7M. Q3 organic sales −1.3%, adjusted continuing-ops EPS $1.70. Q3 GAAP EPS was $5.37 only because of a $1,395M ($4.18/sh) discontinued-operations gain. TTM continuing-ops earnings of about $1,780M against $1,686M of dividends put the continuing payout near 95%. FCF covers the dividend only 1.15x.
**3. Trade Setup.** Entry: $101–103 near the Dec 17 swing low of $100.88. Stop: daily close below $100.80. Target: $107.21 (50-day), then $111.71 (Dec 7 swing high).
**4. Event Risk.** Earnings Jan 26, 2027, the first full quarter after the Kenvue close. Last ex-dividend Dec 4, 2026.

### 5. AUB: Atlantic Union Bankshares (4.89%, FCF 2.60x)
**1. Momentum & Trend Profile.** Price $32.79. Below SMA20 $33.98, SMA50 $36.93 and SMA200 $38.56. 1M −12.45%, RS −15.31 pts. 3M −15.43%, RS −11.28 pts. At the 52-week low zone ($31.16 on Dec 16).
**2. The Catalyst.** Q3 EPS $0.94 vs $0.63 a year ago. Dividend raised to $0.40/qtr in Nov 2026. The selloff is sector-wide on bank CRE stress.
**3. Trade Setup.** Entry: $31.50–32.80 near the low. Stop: daily close below $31.10. Target: $33.98 (20-day), then $36.93 (50-day).
**4. Event Risk.** Earnings Jan 21, 2027. Last ex-dividend Nov 13, 2026. Further CRE credit headlines for regional banks.

### 6. RF: Regions Financial (4.88%, FLAG: OCF fails)
**1. Momentum & Trend Profile.** Price $24.52. Below SMA20 $25.32, SMA50 $27.04 and SMA200 $28.29. 1M −10.85%, RS −13.70 pts. 3M −11.21%, RS −7.05 pts. Dec 16 low $23.17 is the 52-week low.
**2. The Catalyst.** Q3 EPS $0.71 vs $0.61 a year ago. Dividend raised to $0.30/qtr. Capex isn't reported. TTM OCF $902M is below common dividends of $919M, so coverage fails even before capex.
**3. Trade Setup.** Entry: $23.20–24.50. Stop: daily close below $23.15. Target: $25.32 (20-day), then $27.04 (50-day).
**4. Event Risk.** Earnings Jan 22, 2027. Last ex-dividend Dec 1, 2026. Bank-sector CRE headlines.

### 7. DOX: Amdocs (4.82%, FCF 2.41x)
**1. Momentum & Trend Profile.** Price $47.22. Above SMA20 $44.58, below SMA50 $48.83 and SMA200 $57.08. 1M +12.75%, RS +9.90 pts. 3M −18.18%, RS −14.02 pts. Basing after the contract-dispute drop.
**2. The Catalyst.** Shares fell about 44% after a T-Mobile contract dispute, and FY2027 guidance calls for a 14–18% revenue decline. The company is acquiring EIS for $340M. Latest quarter EPS $1.42 vs $0.88 a year ago. FCF covers the dividend 2.41x.
**3. Trade Setup.** Entry: $45–47 on a pullback toward the 20-day, or a close above $48.83. Stop: daily close below $42.70 (Dec 15 swing low). Target: $48.83 (50-day), then $57.08 (200-day).
**4. Event Risk.** Ex-dividend Dec 31, 2026. Earnings Feb 3, 2027. Further T-Mobile contract news.

### 8. SFNC: Simmons First National (4.80%, FCF 2.61x)
**1. Momentum & Trend Profile.** Price $17.95. Below SMA20 $19.16, SMA50 $21.44 and SMA200 $21.81. 1M −17.71%, RS −20.57 pts. 3M −22.71%, RS −18.55 pts. Weakest 1M tape on the list.
**2. The Catalyst.** Q4 provision for credit losses guided at $50–60M, which is the drag. Q3 EPS $0.32 vs a loss a year ago. FCF covers the dividend 2.61x.
**3. Trade Setup.** Entry: $17.30–18.00 only after the stock holds the Dec 16 low. Stop: daily close below $17.25. Target: $19.16 (20-day), then $21.44 (50-day).
**4. Event Risk.** Earnings Jan 19, 2027, which will show the Q4 provision against the $50–60M guide. Last ex-dividend Dec 15, 2026.

### 9. BMY: Bristol Myers Squibb (4.51%, FCF 1.81x)
**1. Momentum & Trend Profile.** Price $56.50. Below SMA20 $59.06, SMA50 $60.55 and SMA200 $60.25. 1M −8.90%, RS −11.75 pts. 3M −10.12%, RS −5.96 pts.
**2. The Catalyst.** The Phase 3 LIBREXIA Stroke trial of milvexian failed on Dec 14, 2026, and the stock fell about 8.5%. The company is buying Halia for $1.8B. Q3 revenue $13,069M vs $12,222M; EPS $1.05 vs $1.08. Dividend raised to $0.635/qtr.
**3. Trade Setup.** Entry: $53–56.50 above the Dec 16 low of $52.58. Stop: daily close below $52.50. Target: $59.06 (20-day), then $60.55 (50-day).
**4. Event Risk.** Ex-dividend Dec 31, 2026 ($0.635). Earnings Feb 2, 2027. LIBREXIA AF readout in Q1 2027.

### 10. OZK: Bank OZK (4.44%, FCF 3.94x)
**1. Momentum & Trend Profile.** Price $44.17. Below SMA20 $44.96, SMA50 $47.74 and SMA200 $48.37. 1M −9.26%, RS −12.12 pts. 3M −5.80%, RS −1.64 pts.
**2. The Catalyst.** Q3 EPS $1.50 beat the $1.43 consensus but was below $1.59 a year ago. Citi flagged its largest credit, a $915M loan. Dividend raised to $0.49/qtr. 28-year record.
**3. Trade Setup.** Entry: $42.50–44.20. Stop: daily close below $42.00 (Dec 16 low $42.07). Target: $47.74 (50-day), then $49.69 (20-day range high).
**4. Event Risk.** Earnings Jan 19, 2027. Last ex-dividend Oct 13, 2026. CRE credit headlines.

### 11. MKC: McCormick (4.25%, FCF 1.82x, payout caveat)
**1. Momentum & Trend Profile.** Price $47.98. At SMA20 $48.04, just above SMA50 $47.67, below SMA200 $49.83. 1M −2.14%, RS −4.99 pts. 3M +0.08%, RS +4.24 pts. Range-bound.
**2. The Catalyst.** The UK CMA raised concerns about the $65B Unilever Foods merger. Q3 EPS $0.36 vs $0.84 a year ago. Dividend raised to $0.51/qtr. Q1 2026 included $886M of equity-investment income; excluding it, the payout is about 80%.
**3. Trade Setup.** Entry: $46.80–48.00. Stop: daily close below $44.80 (20-day low $44.86). Target: $50.60 (Dec 4 swing high), then $51.41.
**4. Event Risk.** Ex-dividend Dec 28, 2026 ($0.51). Earnings Jan 21, 2027. CMA/merger decisions.

### 12. BBY: Best Buy (4.15%, FCF 2.65x)
**1. Momentum & Trend Profile.** Price $92.42. Below SMA20 $98.19 and SMA50 $98.61, above SMA200 $81.62. 1M −7.23%, RS −10.08 pts. 3M +2.11%, RS +6.27 pts. Pullback from the $107.54 high on Dec 7.
**2. The Catalyst.** Q3 (Oct 31) revenue $10,236M vs $9,672M; EPS $1.66 vs $0.66. FCF covers the dividend 2.65x.
**3. Trade Setup.** Entry: $90–92.50 near the Dec 16 low of $89.94. Stop: daily close below $89.90. Target: $98.20–98.61 (20/50-day), then $107.54 (high).
**4. Event Risk.** Next earnings date not posted (last report Nov 24, 2026; typically early March). Last ex-dividend Dec 15, 2026. Holiday-sales data.

### 13. PB: Prosperity Bancshares (4.09%, FCF 2.84x)
**1. Momentum & Trend Profile.** Price $62.64. Below SMA20 $65.49, SMA50 $68.83 and SMA200 $69.76. 1M −12.18%, RS −15.03 pts. 3M −7.57%, RS −3.41 pts. Dec 22 low $61.20 is the 52-week low.
**2. The Catalyst.** Dividend raised 6.67% to $0.64/qtr. Q3 EPS $1.18 vs $1.45 a year ago. ADV50 is 0.98M, under 1M.
**3. Trade Setup.** Entry: $61.20–62.70. Stop: daily close below $61.10. Target: $65.49 (20-day), then $68.83 (50-day).
**4. Event Risk.** Earnings Jan 27, 2027. Last ex-dividend Dec 15, 2026. Bank CRE headlines.

### 14. FAF: First American Financial (4.07%, FCF 4.79x)
**1. Momentum & Trend Profile.** Price $59.93. Below SMA20 $60.51, SMA50 $63.44 and SMA200 $66.89. 1M −7.91%, RS −10.77 pts. 3M −9.57%, RS −5.41 pts.
**2. The Catalyst.** Dividend raised to $0.61/qtr. Q3 EPS $1.72 vs $1.84 a year ago. Title insurer, so rate-sensitive.
**3. Trade Setup.** Entry: $57.50–60.00. Stop: daily close below $57.00 (Dec 16 low $57.05). Target: $63.44 (50-day), then $66.73 (Nov 27 swing high).
**4. Event Risk.** Earnings Feb 10, 2027. Last ex-dividend Dec 8, 2026. Mortgage-rate moves.

### 15. DKS: Dick's Sporting Goods (3.94%, FLAG: FCF fails)
**1. Momentum & Trend Profile.** Price $126.42. Below SMA20 $137.34, SMA50 $141.20 and SMA200 $180.44. 1M −17.46%, RS −20.32 pts. 3M −7.34%, RS −3.18 pts. Near the $120.15 low.
**2. The Catalyst.** Q3 (Oct 31) revenue $5,133M vs $4,168M; EPS $1.87 vs $0.86. TTM FCF $372M is below $443M of dividends (0.84x).
**3. Trade Setup.** Entry: $126–131 only if $125.88 holds. Stop: daily close below $120.10. Target: $137.34 (20-day), then $141.20 (50-day).
**4. Event Risk.** Next earnings date not posted (last report Nov 24, 2026; typically early March). Last ex-dividend Dec 11, 2026.

### 16. PNC: PNC Financial (3.94%, OCF 2.75x)
**1. Momentum & Trend Profile.** Price $202.71. Below SMA20 $205.46, SMA50 $217.19 and SMA200 $227.37. 1M −7.28%, RS −10.13 pts. 3M −10.16%, RS −6.00 pts. Dec 16 low $188.70.
**2. The Catalyst.** Q3 EPS $4.97 vs $4.35 a year ago. Dividend raised to $2.00/qtr. Capex isn't reported; OCF covers dividends 2.75x.
**3. Trade Setup.** Entry: $195–203. Stop: daily close below $188.60. Target: $205.46 (20-day), then $217.19 (50-day).
**4. Event Risk.** Earnings Jan 15, 2027, the first big-bank report of the season. Last ex-dividend Oct 14, 2026.

### 17. ASB: Associated Banc-Corp (3.86%, FCF 4.98x)
**1. Momentum & Trend Profile.** Price $25.88. Below SMA20 $26.84, SMA50 $28.80 and SMA200 $28.91. 1M −12.14%, RS −14.99 pts. 3M −11.90%, RS −7.74 pts.
**2. The Catalyst.** Q3 EPS $0.76 vs $0.73 a year ago. Dividend raised to $0.25/qtr.
**3. Trade Setup.** Entry: $25.00–25.90. Stop: daily close below $24.70 (Dec 16 low $24.74). Target: $26.84 (20-day), then $28.80 (50-day).
**4. Event Risk.** Earnings Jan 21, 2027. Last ex-dividend Dec 1, 2026.

### 18. HPQ: HP Inc. (3.73%, FCF 2.91x)
**1. Momentum & Trend Profile.** Price $33.03. Above SMA20 $30.47, SMA50 $30.18 and SMA200 $26.53. 1M +18.20%, RS +15.35 pts. 3M +5.51%, RS +9.67 pts. Strongest trend on the list, near the $36.23 52-week high.
**2. The Catalyst.** FQ4 (Oct 31) EPS $0.83, flat year over year; revenue $16,004M vs $14,639M. Dividend raised to $0.31/qtr. JPMorgan downgraded on a tougher 2027 outlook after the roughly 18% one-month run.
**3. Trade Setup.** Entry: $30.50–31.50 on a pullback to the 20/50-day. Stop: daily close below $29.90. Target: $34.27 (Oct 26 swing high), then $36.23 (52-week high). Chasing at $33 is extended.
**4. Event Risk.** Next earnings date not posted (last report Nov 24, 2026; typically late February). Last ex-dividend Dec 9, 2026. Memory-cost and PC-demand headlines.

### 19. UBSI: United Bankshares (3.65%, FCF 2.60x)
**1. Momentum & Trend Profile.** Price $41.65. Below SMA20 $42.99, SMA50 $45.88 and SMA200 $45.32. 1M −11.43%, RS −14.28 pts. 3M −11.11%, RS −6.95 pts.
**2. The Catalyst.** Q3 EPS $0.94 vs $0.92. 37 years of increases on stockanalysis; the company cites a 53rd consecutive year of dividends. ADV50 is 0.96M.
**3. Trade Setup.** Entry: $40.00–41.70. Stop: daily close below $39.95 (Dec 16 low $40.02). Target: $42.99 (20-day), then $45.32–45.88 (200/50-day).
**4. Event Risk.** Earnings Jan 21, 2027. Last ex-dividend Dec 11, 2026.

### 20. HOMB: Home BancShares (3.57%, FCF 2.80x)
**1. Momentum & Trend Profile.** Price $25.74. Below SMA20 $26.67, SMA50 $28.46 and SMA200 $28.41. 1M −10.93%, RS −13.79 pts. 3M −11.82%, RS −7.66 pts.
**2. The Catalyst.** Q3 EPS $0.65 vs $0.63. Dividend raised to $0.23/qtr.
**3. Trade Setup.** Entry: $25.00–25.75. Stop: daily close below $24.85 (Dec 16 low $24.91). Target: $26.67 (20-day), then $28.41–28.46 (200/50-day).
**4. Event Risk.** Earnings Jan 20, 2027. Last ex-dividend Nov 10, 2026.

### 21. FITB: Fifth Third Bancorp (3.55%, FCF 1.97x)
**1. Momentum & Trend Profile.** Price $47.24. Below SMA20 $48.02, SMA50 $50.89 and SMA200 $51.89. 1M −7.58%, RS −10.43 pts. 3M −9.32%, RS −5.16 pts.
**2. The Catalyst.** Q3 revenue $3,289M vs $2,301M (acquisition-driven); EPS $0.90 vs $0.91. Dividends are total paid including preferred.
**3. Trade Setup.** Entry: $45.00–47.25. Stop: daily close below $44.40 (Dec 16 low $44.43). Target: $48.02 (20-day), then $50.89 (50-day).
**4. Event Risk.** Earnings Jan 19, 2027. Ex-dividend Dec 31, 2026.

### 22. FFIN: First Financial Bankshares (3.47%, FCF 2.89x)
**1. Momentum & Trend Profile.** Price $25.28. Below SMA20 $26.74, SMA50 $28.85 and SMA200 $31.74. 1M −13.84%, RS −16.69 pts. 3M −22.10%, RS −17.94 pts. Dec 22 low $24.82.
**2. The Catalyst.** Q3 EPS $0.52 vs $0.36 a year ago. Dividend raised to $0.22/qtr.
**3. Trade Setup.** Entry: $24.80–25.30. Stop: daily close below $24.75. Target: $26.74 (20-day), then $28.85 (50-day).
**4. Event Risk.** Earnings Jan 21, 2027. Last ex-dividend Dec 14, 2026.

### 23. ZION: Zions Bancorporation (3.40%, FCF 7.82x)
**1. Momentum & Trend Profile.** Price $56.41. Below SMA20 $57.78, SMA50 $62.01 and SMA200 $64.01. 1M −9.87%, RS −12.73 pts. 3M −11.62%, RS −7.47 pts.
**2. The Catalyst.** Q3 EPS $1.78 vs $1.48 a year ago. Dividend raised to $0.48/qtr. Lowest EPS payout on the list (23.56%).
**3. Trade Setup.** Entry: $54.00–56.50. Stop: daily close below $53.00 (Dec 16 low $53.09). Target: $57.78 (20-day), then $62.01 (50-day).
**4. Event Risk.** Earnings Jan 19, 2027. Last ex-dividend Nov 12, 2026.

### 24. CVX: Chevron (3.39%, FCF 2.45x)
**1. Momentum & Trend Profile.** Price $209.79. Above SMA20 $206.65 and SMA200 $199.07, below SMA50 $214.35. 1M +0.51%, RS −2.34 pts. 3M +2.61%, RS +6.77 pts.
**2. The Catalyst.** Q3 EPS $5.06 vs $1.82 a year ago; revenue $65,618M vs $48,686M. 2027 capex guided at $18.5–19.5B. Oil prices fell recently.
**3. Trade Setup.** Entry: $200–207 on a pullback to the 20/200-day. Stop: daily close below $190.40 (Dec 16 low $190.45). Target: $217.83 (Dec 2 high), then $236.48 (52-week high).
**4. Event Risk.** Earnings Jan 29, 2027. Last ex-dividend Nov 18, 2026. OPEC+ and oil-price moves.

### 25. ADM: Archer-Daniels-Midland (3.35%, FLAG: FCF fails)
**1. Momentum & Trend Profile.** Price $61.89. Below SMA20 $63.68, SMA50 $69.59 and SMA200 $76.26. 1M −4.64%, RS −7.49 pts. 3M −23.71%, RS −19.55 pts.
**2. The Catalyst.** Q3 EPS $1.70 vs $0.22 a year ago, and full-year EPS guidance was lifted. TTM FCF $346M covers only 0.34x of $1,008M of dividends.
**3. Trade Setup.** Entry: $60.50–62.00. Stop: daily close below $60.45 (Dec 16 low $60.51). Target: $63.68 (20-day), then $69.12 (Dec 1 high).
**4. Event Risk.** Earnings Feb 2, 2027. Last ex-dividend Nov 18, 2026. Crop and trade-policy headlines.

### 26. SRE: Sempra (3.32%, FLAG: FCF fails)
**1. Momentum & Trend Profile.** Price $79.24. At SMA20 $79.32, below SMA50 $80.44 and SMA200 $87.28. 1M +0.61%, RS −2.24 pts. 3M +1.68%, RS +5.84 pts. Base between $75.97 and $82.63.
**2. The Catalyst.** Q3 adjusted EPS $1.40 vs $1.21. Completed sale of 45% of Sempra Infrastructure Partners. Utility capex leaves TTM FCF at −$4,869M against $1,653M of dividends.
**3. Trade Setup.** Entry: $76.50–79.30. Stop: daily close below $75.90. Target: $82.63 (Dec 9 high), then $87.08–87.28 (Oct 30 high / 200-day).
**4. Event Risk.** Next earnings date not posted (last report Nov 5, 2026; typically late February). Last ex-dividend Dec 10, 2026.

### 27. MDT: Medtronic (3.06%, FCF 1.91x, payout caveat)
**1. Momentum & Trend Profile.** Price $94.25. Above SMA20 $93.45 and SMA200 $87.89, below SMA50 $96.55. 1M −1.96%, RS −4.81 pts. 3M +6.33%, RS +10.49 pts.
**2. The Catalyst.** FQ2 (Oct 30) revenue $9,364M vs $8,961M; EPS $2.20 includes about $1.55/sh from a ~$1,983M gain on sale of stock in a subsidiary. Excluding it, the payout is about 79%.
**3. Trade Setup.** Entry: $90–93 on a pullback toward the 20-day and the Dec 11 low of $89.64. Stop: daily close below $89.50. Target: $96.55–96.90 (50-day / 20-day high), then $104.49–106.20.
**4. Event Risk.** Next earnings date not posted (last report Nov 24, 2026; typically mid-February). Last ex-dividend Dec 23, 2026.

### 28. DLB: Dolby Laboratories (3.05%, FCF 2.64x)
**1. Momentum & Trend Profile.** Price $50.71. Below SMA20 $54.08, SMA50 $58.55 and SMA200 $57.98, sitting on the 20-day low of $50.65. 1M −10.53%, RS −13.38 pts. 3M −13.41%, RS −9.26 pts.
**2. The Catalyst.** FQ4 adjusted EPS $1.25 vs $1.20 consensus; revenue $373.5M vs $307.0M. Dividend raised to $0.39/qtr.
**3. Trade Setup.** Entry: only after a hold above $50.65; otherwise wait for a close back above $54.08. Stop: daily close below $48.20 (52-week low $48.26). Target: $54.08 (20-day), then $56.90–58.55.
**4. Event Risk.** Earnings Jan 28, 2027. Last ex-dividend Dec 1, 2026.

### 29. ACN: Accenture (3.04%, FCF 2.73x)
**1. Momentum & Trend Profile.** Price $225.27. Below SMA20 $234.13 and SMA50 $240.29, above SMA200 $192.05. 1M −3.03%, RS −5.88 pts. 3M +27.92%, RS +32.07 pts. Pulling back within a strong 3M uptrend.
**2. The Catalyst.** FQ1 (Nov 30) beat: revenue $19,436M vs $18,742M, EPS $4.06 vs $3.54. The FQ2 revenue outlook of $17.85–18.5B is below the $18.66B consensus. Dividend raised to $1.71/qtr.
**3. Trade Setup.** Entry: $211–220 near the Dec 17 low of $210.63. Stop: daily close below $210.50. Target: $240.29 (50-day), then $265.05 (Dec 4 high).
**4. Event Risk.** Ex-dividend Jan 13, 2027. Next earnings date not posted (last report Dec 17, 2026; typically late March).

### 30. ED: Consolidated Edison (3.02%, FLAG: FCF fails)
**1. Momentum & Trend Profile.** Price $118.11. Above SMA20 $117.60, SMA50 $117.33 and SMA200 $110.85. 1M −1.21%, RS −4.06 pts. 3M +14.55%, RS +18.71 pts. Uptrend consolidating under the $122.75 high.
**2. The Catalyst.** Q3 EPS $2.06 vs $1.90 a year ago. Priced a 6M-share offering at $120.40. TTM FCF −$1,050M against $1,235M of dividends.
**3. Trade Setup.** Entry: $113–117 on a pullback toward the Dec 17 low of $112.95. Stop: daily close below $112.90. Target: $122.64–122.75 (highs).
**4. Event Risk.** Next earnings date not posted (last report Nov 5, 2026; typically mid-February). Last ex-dividend Nov 18, 2026. Rate moves.

### 31. LNT: Alliant Energy (3.01%, FLAG: FCF fails)
**1. Momentum & Trend Profile.** Price $71.36, right at SMA20 $71.36, SMA50 $71.33 and SMA200 $71.11. 1M −1.68%, RS −4.53 pts. 3M +12.20%, RS +16.36 pts.
**2. The Catalyst.** Q3 EPS $1.52 vs $1.09 a year ago. Jefferies downgrade; DOE loan package. TTM FCF −$1,463M against $543M of dividends.
**3. Trade Setup.** Entry: $68.50–71.00. Stop: daily close below $68.30 (Dec 17 low $68.36). Target: $74.68 (Dec 4 high), then $78.81 (52-week high).
**4. Event Risk.** Next earnings date not posted (last report Oct 29, 2026; typically mid-February). Last ex-dividend Oct 30, 2026.

### 32. SSB: SouthState Bank (3.00%, FCF 6.21x)
**1. Momentum & Trend Profile.** Price $88.26. Below SMA20 $91.75, SMA50 $99.00 and SMA200 $99.52. 1M −12.83%, RS −15.68 pts. 3M −13.86%, RS −9.70 pts. Dec 16 low $84.12 is the 52-week low.
**2. The Catalyst.** Q3 adjusted EPS $2.30 vs $2.40 consensus; EPS $2.30 vs $2.42 a year ago. Dividend raised to $0.66/qtr. ADV50 is 0.87M.
**3. Trade Setup.** Entry: $84.50–88.30. Stop: daily close below $84.05. Target: $91.75 (20-day), then $99.00–99.52 (50/200-day).
**4. Event Risk.** Earnings Jan 21, 2027. Last ex-dividend Nov 6, 2026.

---

## Near-misses and exclusions
- Payout 60% or more, or GAAP distorted: GPC (GAAP 1,906% after a Q4 2025 unusual charge of −$983.9M; adjusted EPS guide $7.50–$7.75 vs $4.25 dividend, about 55–57%; FCF $762.8M vs dividends $577.7M, 1.32x; planned split into GPC and Motion in Q1 2027), SWK 60.27%, BF.B 60.48%, QSR 60.67%, EMN 62.61% (yield 6.08% as well), SON (GAAP loss on $828.9M goodwill impairment; ADV20 0.97M), PII (GAAP loss, ADV20 0.79M) and WLK (GAAP loss, FCF $12M vs dividends $273M).
- High yield but payout too high: MO 5.75%/91.7%, UPS 5.69%/126%, VZ 5.51%/72%, O 5.45%/224%, NKE 4.94%/86%, CLX 4.71%/90%, BEN 4.31%/69%, PEP 4.19%/74.5%.
- Yield outside 3–6%: HRL 6.29% (payout 128%), EMN 6.08%, CBT 2.99%, NEE 2.97%, XEL 2.96%, TGT 2.92%, SYY 2.80%.
- Streak unclear: CMCSA (yield 4.83%, payout 42.07%) shows 7 growth years on stockanalysis and 18 on dividendstocks, and its quarterly dividend has been flat at $0.330 since Apr 2025.
- ADV under 1M: WSBC, SR, NJR, INGR, CBU, INDB, CFR, SNA, WLY, TOWN, OTTR, NBTB.
- Market cap under $2B: TRN, FRME, HMN, JJSF, STBA and smaller banks.
- Non-US: CNQ and MFC (Canada).
- Delisted: AES (acquired by the GIP/EQT consortium, closed about Dec 2, 2026).

## Sources and as-of dates
- Aristocrats list: https://stockanalysis.com/list/dividend-aristocrats/ (Dec 24, 2026)
- Champions: Dividend Growth Investor 2026 list (early-2026 snapshot, used for membership only)
- Contenders: https://www.dividendstocks.com/tools/dividend-contenders-list/ (Dec 24, 2026)
- Fundamentals, yield, payout, years, ADV20, earnings and ex-dividend dates: stockanalysis.com statistics, quarterly cash-flow and income statements, dividend history (Dec 24, 2026)
- Cross-check: SEC EDGAR XBRL companyfacts (PRU/PNC/RF capex absence, MDT gain, KMB discontinued-operations gain)
- Prices, SMAs, RS, swing levels: Yahoo Finance daily bars via yfinance, intraday about 12:55 PM ET Dec 24, 2026
- News: stockanalysis overview-page headlines (Dec 24, 2026)
