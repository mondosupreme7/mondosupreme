# Stage 2 pullback buy-zone scan — Thu Dec 24, 2026 (half-day session)

Analysis only. No trades, no repo changes. Prices are intraday snapshots from Yahoo Finance daily bars, pulled 12:43–12:45 PM ET while the half-day session was still open (closes 1:00 PM ET). Dec 24 volume is partial, so pullback-volume averages use the full sessions only (through Dec 23). SMAs include today's intraday price.

## Method
- Universe: Finviz screener, pulled 12:39 PM ET. Filters: market cap over $2B (cap_midover), average volume over 1M (sh_avgvol_o1000), price above SMA50 and SMA200. 479 names. 458 matched to Yahoo 2y daily history. The 21 unmatched names are recent listings with fewer than 230 bars (for example QNT, AVEX, HAWK, SPCX), so none can have a 200-day SMA.
- Sectors: growth = Technology plus growth Communication Services / Consumer Cyclical; industrials = Industrials.
- Stage 2: close > SMA50 and close > SMA200, SMA50 higher than 10 sessions ago, SMA200 higher than 20 sessions ago.
- Recent high: highest intraday high over the last 11 sessions (Dec 10–24, about two weeks). Pullback = close 5–12% below that high.
- Declining volume: average volume on full pullback sessions after the high < 20-day and < 50-day average volume (both averages end Dec 23).
- Earnings: Yahoo Finance calendar (via yfinance) and stockanalysis.com.
- Downgrades: stockanalysis.com forecast pages (latest analyst actions), pricetargets.com rating histories, MarketBeat-syndicated Defense World / Markets Daily articles.
- RS: stock return minus SPY return over 21 sessions (1M) and 63 sessions (3M). SPY: 1M +2.8%, 3M −4.2%.
- Anchored VWAP: computed from daily bars as sum(typical price × volume) / sum(volume), typical price = (H+L+C)/3.

## Summary
| # | Ticker | Sector | Mkt cap | Price | SMA50 (10d chg) | SMA200 (20d chg) | Recent high (date) | Off high | Pullback vol vs 20d / 50d | RS 1M / 3M | Support zone | Next earnings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | DUOL | Growth (app software) | $7.98B | 169.16 | 154.53 (+2.98%) | 131.18 (+4.60%) | 182.00 (Dec 18) | −7.05% | 0.62x / 0.48x | +12.3 / +22.1 pp | 163.90–168.00 | Feb 25, 2027 |
| 2 | FROG | Growth (app software) | $14.61B | 117.06 | 105.27 (+3.11%) | 83.10 (+9.33%) | 124.12 (Dec 18) | −5.69% | 0.55x / 0.63x | +9.1 / +35.4 pp | 114.00–115.50 | Feb 11, 2027 |
| 3 | CHYM | Growth (fintech) | $13.08B | 34.12 | 32.22 (+3.27%) | 25.70 (+5.27%) | 36.58 (Dec 10) | −6.74% | 0.81x / 0.94x | +1.1 / +31.6 pp | 32.70–33.30 | Feb 24, 2027 |
| 4 | GEO | Industrials (security services) | $4.30B | 33.09 | 31.02 (+1.67%) | 27.39 (+7.48%) | 35.18 (Dec 17) | −5.94% | 0.79x / 0.82x | +8.6 / +10.2 pp | 32.60–33.30 | Feb 11, 2027 |
| 5 | BOX | Growth (infrastructure software) | $6.36B | 46.04 | 44.47 (+4.45%) | 32.64 (+7.54%) | 48.78 (Dec 10) | −5.61% | 0.84x / 0.95x | −2.6 / +50.9 pp | 44.25–45.45 | Mar 2, 2027 |

Market caps are from stockanalysis.com. GEO carries a flag: Weiss Ratings cut it from Buy (B-) to Hold (C+) on Dec 17, 2026, and Wall Street Zen cut it from Buy to Hold on Dec 12. Both are quantitative rating services. No sell-side broker downgrade was found.

## Trade cards

### 1. DUOL — Duolingo
1. **Momentum & Trend Profile:** Price 169.16. SMA20 163.92 (157.78 five sessions ago), SMA50 154.53 (150.05 ten sessions ago, +2.98%), SMA200 131.18 (125.41 twenty sessions ago, +4.60%). SMA50 is above SMA200. RS vs SPY: +12.3 pp over 1M, +22.1 pp over 3M. High 182.00 on Dec 18; now −7.05%. Pullback volume on the full sessions Dec 21–23 averaged 0.60M, which is 0.62x the 20-day average (0.98M) and 0.48x the 50-day average (1.26M). By day: 0.95M, 0.42M, 0.44M. Liquidity note: the 20-day average is 0.98M, just under 1M, but the 50-day average is 1.26M and Finviz's average-volume >1M filter included DUOL.
2. **Catalyst:** Q3 2026 (reported Nov 3) beat expectations. DAU growth accelerated to 29% YoY and revenue growth accelerated, and the stock rose about 31% on Nov 4 (stockanalysis news feed / TheFly). JPMorgan upgraded it to Overweight on Dec 11 (PT $155→$200). D.A. Davidson raised its PT to $190 on Dec 16. Headwinds: a proposed securities class action over the AI/ads push (early December) and a BofA Underperform rating (reiterated Nov 5).
3. **Trade Setup:** Entry/support zone 163.90–168.00: the rising 20-day SMA (163.92) and the pullback lows of 168.01 (Dec 23) and 167.61 (Dec 24). Price is in the zone now. Stop: daily close below 159.50, under the AVWAP anchored at the Nov 3 earnings low (160.18). Primary target 182.00, the Dec 18 high; stretch target 192.92, the 52-week high. Deeper support if the zone fails: 160.2 (earnings AVWAP), then 154.5–155.6 (SMA50 154.53, Dec 16 swing low 154.62).
4. **Event Risk:** Next earnings Feb 25, 2027 (Yahoo). Macro: jobs report Jan 8, CPI Jan 13, FOMC Jan 26–27, 2027. The class-action headlines are a sentiment risk.

### 2. FROG — JFrog
1. **Momentum & Trend Profile:** Price 117.06. SMA20 114.01 (110.75 five sessions ago), SMA50 105.27 (102.10 ten sessions ago, +3.11%), SMA200 83.10 (76.01 twenty sessions ago, +9.33%). RS vs SPY: +9.1 pp over 1M, +35.4 pp over 3M. High 124.12 on Dec 18, which is also the 52-week high; now −5.69%. Pullback volume on Dec 21–23 averaged 1.65M, which is 0.55x the 20-day average (3.02M) and 0.63x the 50-day average (2.64M). By day: 2.04M, 1.67M, 1.26M.
2. **Catalyst:** Blowout Q3 2026 on Nov 5. Revenue was $179.2M, up 31% YoY, against a $165.5M consensus; EPS was 32c against 23c; cloud revenue grew 60%. FY26 revenue guidance was raised to $680–682M from $648–652M, and the stock rose about 36% that day. Since then RBC raised its PT to $130 (Dec 18) and KeyBanc to $130 (Dec 4). The Dec 7–11 drop of about 13.7% came in the same week two directors disclosed sales (Longbridge weekly review, Dec 12).
3. **Trade Setup:** Entry/support zone 114.00–115.50: the rising 20-day SMA (114.01), the Dec 23 low (114.59) and the Dec 22 low (115.42). Stop: daily close below 111.50, under the Dec 17 low of 112.00. Primary target 124.12, the Dec 18 high / 52-week high. The Dec 18 gap (118.85–119.52) has already filled: Dec 22 traded down to 115.42.
4. **Event Risk:** Next earnings Feb 11, 2027 after the close (Yahoo; Longbridge). Macro: Jan 8 jobs, Jan 13 CPI, Jan 26–27 FOMC. Further insider selling is a headline risk.

### 3. CHYM — Chime Financial
1. **Momentum & Trend Profile:** Price 34.12. SMA20 34.36, SMA50 32.22 (31.20 ten sessions ago, +3.27%), SMA200 25.70 (24.41 twenty sessions ago, +5.27%). RS vs SPY: +1.1 pp over 1M, +31.6 pp over 3M. High 36.58 on Dec 10 (Dec 9 high was 36.94, the 52-week high); now −6.74%. Pullback volume on Dec 11–23 averaged 6.05M, which is 0.81x the 20-day average (7.46M) and 0.94x the 50-day average (6.45M). Dec 18 printed 12.43M (1.67x), the quarterly options-expiration Friday.
2. **Catalyst:** Q3 2026 (Nov 4): revenue $718M, up 32%, the third straight GAAP-profitable quarter, and Q4 guidance was raised. Added to the S&P MidCap 400 effective before the open on Nov 18. A new CFO, Adam Meister, starts Jan 20, 2027. Zacks upgraded it to Strong Buy on Dec 17. Barclays raised its PT to $44 (Dec 15) and BMO to $42 (Dec 18). A director sold 225,000 shares on Dec 17.
3. **Trade Setup:** Entry/support zone 32.70–33.30: the swing lows of 32.71 (Dec 16) and 33.08 (Dec 10), with the rising SMA50 (32.22) just below. Stop: daily close below 32.00, under the SMA50. Primary target 36.94, the 52-week high. Price is above the zone now, so this is a buy-the-dip level, not a current entry.
4. **Event Risk:** Next earnings Feb 24, 2027 (Yahoo). CFO transition Jan 20. Macro: Jan 8 jobs, Jan 13 CPI, Jan 26–27 FOMC.

### 4. GEO — GEO Group (flagged)
1. **Momentum & Trend Profile:** Price 33.09. SMA20 33.52 (price slightly below it), SMA50 31.02 (30.51 ten sessions ago, +1.67%), SMA200 27.39 (25.48 twenty sessions ago, +7.48%). RS vs SPY: +8.6 pp over 1M, +10.2 pp over 3M. High 35.18 on Dec 17, which is also the 52-week high; now −5.94%. Pullback volume on Dec 18–23 averaged 2.10M, which is 0.79x the 20-day average (2.65M) and 0.82x the 50-day average (2.55M). By day: 2.96M, 2.47M, 1.43M, 1.54M.
2. **Catalyst:** Q3 2026 (Nov 5) was a beat-and-raise: record revenue of $761.1M (+12%) and adjusted net income +48%, with guidance raised. It completed the $453M sale of the Tacoma ICE center and announced a $500M accelerated share repurchase (late November). It won a 10-year Big Spring, TX ICE contract for 2,329 beds.
3. **Trade Setup:** Entry/support zone 32.60–33.30: the Dec 17 swing low (32.61) and the AVWAP anchored at the Nov 30 breakout (33.29). Price is in the zone now. Stop: daily close below 31.90, under the AVWAP anchored at the Nov 5 earnings low (31.86) and the SMA50 (31.02). Primary target 35.18, the 52-week high.
4. **Event Risk:** Next earnings Feb 11, 2027 (Yahoo/stockanalysis). Macro: Jan 8 jobs, Jan 13 CPI, Jan 26–27 FOMC. Federal detention policy and budget headlines.
- **Downgrade flag:** Weiss Ratings cut GEO from Buy (B-) to Hold (C+) on Dec 17, and Wall Street Zen from Buy to Hold on Dec 12 (Defense World / MarketBeat, pricetargets.com). Neither is a sell-side broker. Texas Capital maintained Buy and raised its PT to $39 on Dec 10. If quantitative-rating cuts count as downgrades, drop GEO. The replacement would be PCOR or DBX, but neither is a clean pass (see near-misses).

### 5. BOX — Box
1. **Momentum & Trend Profile:** Price 46.04. SMA20 46.68 (price slightly below it), SMA50 44.47 (42.58 ten sessions ago, +4.45%), SMA200 32.64 (30.35 twenty sessions ago, +7.54%). RS vs SPY: −2.6 pp over 1M, +50.9 pp over 3M. High 48.78 on Dec 10 (Dec 4 high was 51.09, the 52-week high); now −5.61%. Pullback volume on Dec 11–23 averaged 2.69M, which is 0.84x the 20-day average (3.20M) and 0.95x the 50-day average (2.84M). Dec 18 printed 4.83M (1.51x, expiration Friday). Volume has faded since: 1.97M, 1.76M, 1.47M.
2. **Catalyst:** FQ3 2027 (Dec 1): adjusted EPS 44c vs 39c consensus, revenue $333M vs $329M, up 11%. Operating margin was 30.2% and net retention 107%, and FY27 revenue and billings guidance was raised. On Dec 2 the stock gapped up (Dec 1 high 45.72, Dec 2 low 46.85). AI tie-ups with Nvidia and Anthropic (Anthropic partnership expanded about Dec 17). Citi maintained Buy with a $57 PT on Dec 24.
3. **Trade Setup:** Entry/support zone 44.25–45.45: the Dec 15 swing low (44.25), the rising SMA50 (44.47) and the AVWAP anchored at the Dec 15 low (45.46). Stop: daily close below 43.50, under the SMA50 and the swing low. Primary target 51.09, the 52-week high; the first hurdle is 48.78 (Dec 10 high). Price is above the zone now.
4. **Event Risk:** Next earnings Mar 2, 2027 (Yahoo). Macro: Jan 8 jobs, Jan 13 CPI, Jan 26–27 FOMC. RBC has a Sell rating (maintained Dec 2, PT $35).

## Near-misses
- PCOR: Stage 2, −6.47% from 79.70 (Dec 10). Pullback volume is 0.99x the 20-day average, so not clearly declining. 1M RS −2.1 pp.
- DBX: Stage 2, −5.81% from 38.07 (Dec 10), volume 0.72x/0.78x. Close 35.86 sits right on the SMA50 (35.91). 1M RS −4.8 pp. Citi maintained Sell on Dec 17.
- VIK: Stage 2, −6.42% from 103.63 (Dec 11). The pullback began on 1.53x volume (Dec 14), and the average is 0.97x the 20-day. 1M RS −6.7 pp. Cruise/travel, not clearly growth or industrial.
- DOCU: −4.72% from 84.72 (Dec 10), under the 5% minimum. Close is near the SMA50 (80.36).
- STGW: −5.08% from 11.41 (Dec 22), but that high is a lower high. It is −10.4% from 12.10 (Dec 4). Price is below the SMA20. 1M RS −2.6 pp.
- U: Stage 2, −5.2%, but pullback volume is 1.13x the 20-day average.
- ZETA: −5.1%, but pullback volume is 1.62x the 20-day average.
- SPOT: −4.9% from the Dec 11 high, just under 5%. Swedish issuer.
- CMG (−9.3%) and LION (−10.6%): pullback volume above average.
- PSN (−8.3%), FFIV (−5.6%), GTLB, PINS, NCLH, ACM, UAL: not Stage 2 (SMA200 falling or price below an SMA).
- QNT, AVEX: recent listings with fewer than 200 bars, so no 200-day SMA.
- SN (−8.6% from Dec 7): the high is older than about two weeks on the 11-session definition, and it fell on Dec 22 on heavier volume.

## Sources
- Finviz screener: https://finviz.com/screener.ashx?v=111&f=cap_midover,sh_avgvol_o1000,ta_sma50_pa,ta_sma200_pa (12:39 PM ET)
- Yahoo Finance daily bars via yfinance (2y), pulled 12:40–12:45 PM ET Dec 24, 2026; Yahoo earnings calendar via yfinance
- stockanalysis.com quote and forecast pages: https://stockanalysis.com/stocks/{duol,frog,geo,chym,box}/ and /forecast/
- pricetargets.com rating histories: https://www.pricetargets.com/NYSE/GEO/ and the NASDAQ/NYSE pages for DUOL, FROG, CHYM, BOX
- Defense World (MarketBeat feed): https://www.defenseworld.net/2026/12/19/geo-group-nysegeo-rating-lowered-to-hold-c-at-weiss-ratings.html ; https://www.defenseworld.net/2026/12/24/investment-analysts-recent-ratings-updates-for-chime-financial-chym.html ; https://www.defenseworld.net/2026/12/18/duolingo-nasdaqduol-stock-gets-price-target-increase-from-da-davidson.html
- Markets Daily: https://www.themarketsdaily.com/2026/12/15/investment-analysts-weekly-ratings-changes-for-box-box.html
- Longbridge JFrog weekly review, Dec 12, 2026: https://longbridge.com/zh-CN/news/308549481
- BLS January 2027 release schedule: https://www.bls.gov/schedule/2027/01_sched.htm
- Federal Reserve FOMC calendar: https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm
- Working files: /workspace/strategy-scout-research/screens/stage2-pullback/ (detail2.txt, avwap.txt, metrics_all.csv, finviz pages)
