# Tight-base consolidation breakout scan — Dec 24, 2026

Analysis only. No trades, no repo changes. Prices are **Dec 24, 2026 closing prices** (half-day session, closed 1:00 PM ET). The shared Yahoo daily file was pulled at 12:41 PM ET, before the close, so the Dec 24 bars for the shortlist and SPY were refreshed from Yahoo Finance (yfinance) after 1:01 PM ET.

## Method
- **Universe:** Finviz screener, Market Cap Mid ($2B–$10B) plus Large ($10B–$200B), Average Volume over 1M shares: 1,254 names. Kept those with Finviz market cap $2B–$50B: **1,032**. (Finviz `cap_2to50` is ignored by the free screener, so the band was applied from the market-cap field.)
- **Daily OHLCV:** Yahoo Finance daily bars (unadjusted), 1 year, from `screens/data/prices_1y.csv`. 18 established names were missing from that file and were downloaded separately with yfinance. None of them passed. IRDM returned only one bar, so it was not checked.
- **3-month gain:** Dec 24 close vs Sep 25, 2026 close (63 sessions). 163 names were up at least 20%.
- **Base:** a window of 10–25 sessions (2–5 weeks) ending Dec 24. Width = (range high − range low) / range low, must be under 10%. "Near the top" = close within about 3% of the range high.
- **Deal-pinned names excluded:** stocks locked at a cash takeover price. They show a very tight range, but it comes from the deal, not from accumulation.
- **SPY (benchmark):** close 740.21. 1M +2.98% (from 718.78 on Nov 24). 3M −4.04% (from 771.35 on Sep 25). RS = stock return minus SPY return, in percentage points.
- **Volume:** base average uses full sessions only (the half-day is excluded), compared with the 20 sessions before the base.
- **Trade math:** trigger = range high + $0.01. Target = measured move (range high + base depth). Stop = below the latest higher swing low inside the base, or below the range low. With a stop under the range low, R:R to the measured move is about 1:1 for every name.

## Summary table (ranked by base quality)

| # | Ticker | Close 12/24 | Mkt cap | 3M gain (9/25 → 12/24) | Base start (sessions) | Range low – high | Width | Below range high | Breakout trigger | Base vol vs prior 20 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | YUMC | 52.92 | $17.8B | +30.8% (40.47 → 52.92) | Nov 25 (21) | 50.31 – 53.84 | 7.0% | 1.7% | 53.85 | 0.93x (2nd half 0.51x 1st half) |
| 2 | TSN | 63.65 | $21.5B | +25.0% (50.92 → 63.65) | Nov 23 (23) | 61.17 – 64.98 | 6.2% | 2.1% | 64.99 | 0.91x |
| 3 | YUM | 167.83 | $45.1B | +21.1% (138.63 → 167.83) | Nov 24 (22) | 161.98 – 171.65 | 6.0% | 2.2% | 171.66 | 0.83x |
| 4 | WMG | 34.46 | $18.0B | +27.0% (27.14 → 34.46) | Nov 20 (24) | 31.77 – 34.62 | 9.0% | 0.5% | 34.63 | 0.87x |
| 5 | JAN | 36.65 | $12.3B | +21.9% (30.05 → 36.65) | Dec 3 (16) | 33.72 – 36.71 | 8.9% | 0.2% | 36.72 | 0.65x |
| 6 | HTHT | 53.48 | $16.9B | +27.3% (42.00 → 53.48) | Nov 19 (25) | 50.66 – 54.94 | 8.4% | 2.7% | 54.95 | 0.97x |
| 7 | VRDN | 40.70 | $4.6B | +98.8% (20.47 → 40.70) | Dec 2 (17) | 37.83 – 41.44 | 9.5% | 1.8% | 41.45 | 0.62x |
| 8 | SNN | 32.41 | $13.4B | +20.4% (26.91 → 32.41) | Nov 19 (25) | 29.79 – 32.41 | 8.8% | 0.0% | 32.42 | 0.80x |

## Trade cards

### 1. YUMC — Yum China Holdings
1. **Momentum & Trend Profile:** Close 52.92. SMA20 52.07 (+1.6%), SMA50 49.66 (+6.6%, rising: 47.55 ten sessions ago), SMA200 46.52 (+13.8%). RS vs SPY: 1M −0.7pp (stock +2.3%), 3M +34.8pp. 3M gain +30.8%. Base width 7.0%. The flattest base on the list: net change over the base +1.1%, closes capped at 52.94.
2. **The Catalyst:** Q3 2026 (reported Nov 3): revenue +8%, operating profit +13%, diluted EPS +20%, adjusted EPS $0.91 vs $0.90 consensus. 15th straight quarter of same-store transaction growth. On Nov 12 the company passed 20,000 stores and set a target of 30,000 within four years. The stock rallied from about 45 in late October to 53 by late November.
3. **Trade Setup:** Trigger **53.85**, above the 53.84 high of Dec 7 (the base ceiling, retested at 53.35 on Dec 15). Entry zone 53.85–54.40. Stop 51.20, below the Dec 17 swing low of 51.21 (risk 4.9%). Deeper invalidation below the 50.31 base low (Dec 3). Target **57.37**, the measured move (53.84 + 3.53). The 52-week high of 58.39 (Feb 6) sits just above it. R:R 1.33.
4. **Event Risk:** Next earnings Feb 3, 2027 (stockanalysis.com), outside a 3–5 week hold but inside a 3-month hold. Ex-dividend Dec 1 has passed. Macro: jobs report Jan 8, CPI Jan 13, FOMC Jan 26–27. China consumer and policy headlines are an added risk.

### 2. TSN — Tyson Foods
1. **Momentum & Trend Profile:** Close 63.65. SMA20 62.94 (+1.1%), SMA50 60.60 (+5.0%, rising: 58.54 ten sessions ago), SMA200 59.42 (+7.1%). RS vs SPY: 1M −2.6pp, 3M +29.0pp. 3M gain +25.0%. Base width 6.2%, flat (net +0.8%).
2. **The Catalyst:** Fiscal Q4 2026 (Nov 16): revenue $14.59B vs about $14.1B consensus, adjusted EPS $0.61 vs $0.60, dividend raised 2%. The stock jumped about 10% that day. Offsetting: FY2027 sales guided down 3.5–5.5%, and the beef segment loss widened 86% to $514M (IBTimes, Nov 17).
3. **Trade Setup:** Trigger **64.99**, above 64.98 (Dec 7 high). The Nov 20 high of 65.75 is just above it, so a clean breakout needs 65.76. Entry 64.99–65.80. Stop 61.95, below the Dec 17 swing low of 61.96 (risk 4.7%). Deeper invalidation below 61.17 (Dec 1 base low). Target **68.79**, the measured move. The 52-week high of 69.48 (May 5) is just above it. R:R 1.25.
4. **Event Risk:** Next earnings Feb 1, 2027 (stockanalysis.com). Macro dates as above. Beef and cattle-cost headlines, plus the USDA meatpacking review.

### 3. YUM — Yum! Brands
1. **Momentum & Trend Profile:** Close 167.83. SMA20 166.55 (+0.8%), SMA50 161.21 (+4.1%, rising: 156.33 ten sessions ago), SMA200 154.34 (+8.7%). RS vs SPY: 1M −2.1pp, 3M +25.1pp. 3M gain +21.1%. Base width 6.0%, flat (net +0.8%).
2. **The Catalyst:** No single fresh catalyst found in December headlines. The stockanalysis news feed shows product launches, a credit-facility refinancing, and a BNP Paribas initiation at Outperform with a $189 target. Q3 results came Nov 2 (Morningstar/Business Wire listing). Treat the catalyst as trend continuation, not a new event.
3. **Trade Setup:** Trigger **171.66**, above 171.65 (Dec 14 high, also the 52-week high). Entry 171.66–173.40. Stop 161.97, below the 161.98 base low of Dec 21 (risk 5.6%). Target **181.32**, the measured move (171.65 + 9.67). R:R 1.0.
4. **Event Risk:** Next earnings Feb 3, 2027. Macro dates as above. Volume in the second half of the base was 1.51x the first half, partly from the Dec 16–18 selloff (Dec 18: 4.68M shares).

### 4. WMG — Warner Music Group
1. **Momentum & Trend Profile:** Close 34.46. SMA20 33.19 (+3.8%), SMA50 32.24 (+6.9%, rising), SMA200 29.26 (+17.8%). RS vs SPY: 1M +3.4pp, 3M +31.0pp. 3M gain +27.0%. Base width 9.0%. The base drifts up: higher lows from 32.34 (Dec 17), and Dec 24 set a new base high of 34.62.
2. **The Catalyst:** Fiscal Q4 2026 (Nov 19): FY revenue +9% reported, +10% adjusted. Adjusted OIBDA +19%, EPS +22%. Fiscal Q4 subscription revenue growth accelerated to 15%. FY2027 targets are high-single-digit revenue growth and double-digit adjusted OIBDA and EPS growth. Price targets were raised at Jefferies ($38), JPMorgan ($43), Guggenheim, Bernstein, Barclays and BofA (stockanalysis.com news).
3. **Trade Setup:** Trigger **34.63**, above today's 34.62 high (above the prior base high of 34.47 on Dec 11). Entry 34.63–35.00. Stop 32.33, below the Dec 17 higher low of 32.34 (risk 6.6%). Deeper invalidation below 31.77 (Nov 27). Target **37.47**, the measured move. Resistance at the 52-week high of 35.42 (May 22) comes first. R:R 1.23.
4. **Event Risk:** Next earnings Feb 4, 2027. Macro dates as above.

### 5. JAN — Janus Living (senior-housing REIT)
1. **Momentum & Trend Profile:** Close 36.65. SMA20 35.13 (+4.3%), SMA50 32.33 (+13.4%, rising), SMA200 about 29.06 (+26.1%). Listed since Mar 20, 2026 (194 sessions), so the SMA200 is the average of the available history. Finviz shows +26.09% vs SMA200. RS vs SPY: 1M +7.7pp, 3M +26.0pp. 3M gain +21.9%. Base width 8.9%, at the top of the range (Dec 24 high 36.71 = 52-week high).
2. **The Catalyst:** Q3 (Nov 2) beat on revenue ($268.3M) and raised FY2026 FFO guidance to $0.97–$0.99. An upsized 26.25M-share secondary priced at $28.50 cleared a financing overhang. Price targets were raised at Barclays ($39), Wells Fargo ($36) and others (Tickeron, Dec 5; stockanalysis.com).
3. **Trade Setup:** Trigger **36.72**, above 36.71 (Dec 24 high, 52-week high). Entry 36.72–37.10. Stop 34.32, below the Dec 10 swing low of 34.33 (risk 6.5%). Deeper invalidation below 33.72 (Dec 3 base low). Target **39.70**, the measured move. No overhead supply, since it is at a 52-week high. R:R 1.24.
4. **Event Risk:** Next earnings estimated Feb 25, 2027 (TipRanks, unconfirmed). Monthly dividend payer; last ex-dividend Dec 18. Rate-sensitive REIT, so CPI and FOMC matter more than usual. Follow-on equity offerings are a risk after the November secondary.

### 6. HTHT — H World Group (ADR)
1. **Momentum & Trend Profile:** Close 53.48. SMA20 53.07 (+0.8%), SMA50 50.74 (+5.4%, rising), SMA200 47.06 (+13.6%). RS vs SPY: 1M −0.2pp, 3M +31.4pp. 3M gain +27.3%. Base width 8.4%.
2. **The Catalyst:** Q3 (Nov 16): revenue RMB 7.75B vs 7.33B consensus, adjusted EPS RMB 6.23 vs 5.60 (+16% surprise). Revenue +11.3%, adjusted EBITDA +22.8%. FY2026 revenue guidance raised. The stock rose 10.6% on the report. StoneX raised its target to $64 and Jefferies to $68.
3. **Trade Setup:** Trigger **54.95**, above 54.94 (Dec 14 high). Entry 54.95–55.50. Stop 50.79, below the Dec 18 swing low of 50.80 (risk 7.6%). The base low is 50.66 (Nov 19). Target **59.22**, the measured move. The 52-week high of 56.64 (Feb 26) is overhead. R:R 1.03.
4. **Event Risk:** Next earnings estimated Mar 24, 2027 (TipRanks, unconfirmed). China travel and macro headlines. Half-day volume Dec 24 was 0.23M.

### 7. VRDN — Viridian Therapeutics
1. **Momentum & Trend Profile:** Close 40.70. SMA20 39.26 (+3.7%), SMA50 32.07 (+26.9%, rising), SMA200 22.64 (+79.8%). RS vs SPY: 1M +11.0pp, 3M +102.9pp. 3M gain +98.8%. Base width 9.5%. Rising base: Dec 24 high 41.44 = 52-week high, close 1.8% below it.
2. **The Catalyst:** Lumvoa launch: $24.7M revenue in its first commercial quarter, 100+ patients on therapy. Positive phase 1 for VRDN-008. BofA initiated at Buy with a $47 target. Wells Fargo raised its target to $39. The stock rose 34% in a month (stockanalysis.com news; Yahoo Finance headline).
3. **Trade Setup:** Trigger **41.45**, above 41.44 (Dec 24 high). Entry 41.45–41.90. Stop 39.04, below the Dec 17 swing low of 39.05 (risk 5.8%). Deeper invalidation below 37.83 (Dec 7). Target **45.05**, the measured move. No overhead supply. R:R 1.49.
4. **Event Risk:** Next earnings estimated Feb 25, 2027 (MarketBeat, unconfirmed). Biotech headline risk: a subcutaneous BLA is targeted for Q1 2027, so news could land inside the hold.

### 8. SNN — Smith & Nephew (ADR)
1. **Momentum & Trend Profile:** Close 32.41, at the base high. SMA20 31.42 (+3.2%), SMA50 30.82 (+5.2%, rising), SMA200 30.37 (+6.7%). RS vs SPY: 1M +2.2pp, 3M +24.5pp. 3M gain +20.4%, barely over the 20% bar. Base width 8.8%, but it is a rising channel (net +8.5%), not a flat range.
2. **The Catalyst:** Weak. Q3 (Nov 4) underlying growth was 3.4%, and the FY26 outlook was cut to about 3%. Cevian Capital disclosed a holding threshold crossing on Dec 8. New CFO from Nov 30. The December rise has no clear single driver in the sources checked.
3. **Trade Setup:** Trigger **32.42**, above 32.41 (Dec 24 high and close). Entry 32.42–32.75. Stop 30.93, below the Dec 18 swing low of 30.94 (risk 4.6%). Deeper invalidation below 29.79 (Nov 19). Target **35.03**, the measured move. The 52-week high of 37.09 (Feb 27) is well above. R:R 1.75.
4. **Event Risk:** Next earnings estimated Mar 1, 2027 (MarketBeat, unconfirmed). Macro dates as above.

## Near-misses and exclusions
- **PFGC** 111.46: 5-week base, width 7.8%, but 3.2% below the 115.17 high (Dec 11). Volume contracted to 0.63x. Next earnings Feb 3, 2027.
- **VLTO** 117.69: 2.6-week base from Dec 8, width 5.9%, 1.5% below 119.43. Volume did not contract (1.08x). Overhead at the 122.00 high of Dec 4. Ex-dividend Dec 31. Earnings Feb 2, 2027.
- **EIX** 64.86: 5-week base, width 7.7%, 0.7% below 65.29. Below its SMA200 (66.83), volume 1.11x, ex-dividend Jan 7, 2027.
- **ROL** 38.70: 5-week base, width 9.8%, 0.3% below 38.83. Below its SMA200 (42.42), 41% under its 52-week high.
- **OUT** 34.67: base from Dec 8, width 9.7%, at its high. Volume expanded (1.42x). Just under the 52-week high of 34.96.
- **ALC** 78.87, **VRSK** 215.45: V-shaped recoveries to the top of the range, not sideways bases.
- **MBGL** 25.53: 3.4-week width 10.9%, just over 10%.
- **CART** 56.50: tight range, but it is the target of DoorDash's pending $17B+ acquisition, which faces DOJ and Senate scrutiny. Deal-driven, so excluded.
- **Deal-pinned takeover targets excluded:** INSM (Sanofi), PTC (Schneider Electric), BILL, ADT, BRZE (Salesforce), OPCH (CD&R/McKesson), LIND, MOD/Modexus (Samsung, $253 area from Dec 9), RYTM (AstraZeneca, about $128 from Dec 15), RXO (C.H. Robinson deal), SGRY (UnitedHealth bid).

## Sources
- Finviz screener: https://finviz.com/screener.ashx?v=111&f=cap_mid,sh_avgvol_o1000 and f=cap_large,sh_avgvol_o1000 (pulled Dec 24, 2026, about 12:45 PM ET)
- Yahoo Finance daily history via yfinance (Dec 24 closes refreshed after 1:01 PM ET)
- stockanalysis.com quote and statistics pages for WMG, YUMC, YUM, HTHT, JAN, VRDN, PFGC, TSN, SNN, VLTO, EIX, ROL, OUT, ALC, CART (earnings dates, ex-dividend dates, news headlines), Dec 24, 2026
- MarketBeat / TipRanks earnings pages for estimated dates (VRDN, SNN, ALC, EIX, JAN, HTHT, OUT)
- Tickeron, JAN +17.1% month (Dec 5, 2026): https://tickeron.com/blogs/janus-living-jan-the-story-behind-the-17-1-month-in-this-senior-housing-reit-55567/
- IBTimes Australia, Tyson Q4 (Nov 17, 2026): https://www.ibtimes.com.au/tyson-foods-shares-jump-revenue-dividend-1878701
- BLS January 2027 schedule: https://www.bls.gov/schedule/2027/01_sched_list.htm (jobs Jan 8, CPI Jan 13, PPI Jan 14)
- Federal Reserve FOMC calendar: https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (Jan 26–27, 2027)
- Deal reports (search results): ascnews.com (SGRY/UnitedHealth), Seeking Alpha (RXO/C.H. Robinson), Reuters (Sanofi/Insmed), Dealroom (Schneider/PTC), martechedition.com (Salesforce/Braze), Minichart (Option Care/CD&R-McKesson), TheStreet (ADT), SEC exhibit (Lindblad), Network World (Samsung/Modexus), BioPharma Dive (AstraZeneca/Rhythm)
