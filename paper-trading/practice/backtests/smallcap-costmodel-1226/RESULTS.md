# Small-cap universe and spread cost model: results (smallcap-costmodel-1226)

Infrastructure record, Sat Dec 26, 2026 (ET). Simulated paper-trading research only. No strategy returns were computed. Data files stay on the box under `/workspace/smallcap-universe/` and are not committed.

## 1. Sources checked

| source | finding |
|---|---|
| Alpaca assets API, status=inactive | 19,119 inactive US equities, but 16,223 are OTC. Only 2,286 are on NYSE/NASDAQ/AMEX. Many delisted listed names are missing entirely (TWTR, SIVB, FRC, CTXS, YHOO, LNKD). Not usable alone as a delisted universe. |
| Alpaca SIP daily bars, requested by symbol | Start 2016-01-04; nothing earlier on SIP or IEX. Returns bars for delisted symbols even when the assets list omits them (TWTR, SIVB, FRC, ATVI, CELG, LNKD, YHOO). Minute bars and quotes are also returned for delisted symbols. |
| Alpaca corporate actions | Name changes (FB->META, SQ->XYZ), forward and reverse splits, stock dividends, spin-offs from 2016. Useful for ticker changes and split adjustment. |
| Alpaca ticker handling | Old symbol keeps its own history up to the rename (FB ends 2022-06-08). The new symbol carries the history back (XYZ includes the SQ period). Reused tickers are spliced: BBBY has the old company to 2023 and a new company from 2025; META in early 2022 is a different ETF. Some delisted histories are missing or partial (GRUB has bars only from 2021-06; Silvergate's SI has none). |
| SEC fails-to-deliver files | Free, twice monthly (monthly in 2004-2009), 2004-03 to 2026-11. Each row has settlement date, CUSIP, symbol, description and price. Covers about 98-99% of directory-listed common stocks within +/-6 months from 2009 on. Includes delisted names and OTC. Used as the point-in-time backbone, with CUSIP to separate ticker reuse. |
| NASDAQ Trader symbol directories (archived copies, 2008-2026) | Give exchange, ETF flag and security name. nasdaqlisted snapshots are frequent; otherlisted (NYSE/AMEX) snapshots are sparse, with gaps in 2012, 2014-2016, 2021 and 2023. Used to classify listed common stocks. |
| SEC EDGAR | company_tickers files are current only. Submissions for delisted companies often have empty ticker lists (for example Twitter, Activision). Form 25-NSE gives CIK and security class but no ticker. Not usable alone for a historical ticker universe. |
| Yahoo v8 chart API | Returns "No data found, symbol may be delisted" for TWTR, SIVB, RAD, SIVBQ, BBBYQ, LEHMQ, JCPNQ, SHLDQ. Not usable for delisted names. |
| Stooq | CSV and bulk download endpoints returned a JavaScript browser-check page. Not usable from the box. |
| Wikipedia S&P 400 / S&P 600 change lists | S&P 400 changes from 2012; S&P 600 changes only from 2019. Index-only, not a full small-cap universe, and no free historical Russell membership was found. |

**Recommended source:** point-in-time universe from SEC fails-to-deliver (symbol + CUSIP spells), classified as listed common stock with NASDAQ Trader directory snapshots, priced with Alpaca SIP daily bars requested by symbol, with Alpaca corporate actions for splits and renames. Usable from 2016 only, because no free source checked here gives pre-2016 prices for delisted non-S&P 500 names.

Universe definition: US common stocks on NYSE, NASDAQ or NYSE American. ETFs, funds, warrants, units, rights, preferreds, notes and ADRs are excluded by directory security name and ETF flag. Ticker reuse is split into separate episodes when the CUSIP issuer changes and trading is not continuous.

## 2. Coverage by year

"Names" = distinct listed-common-stock episodes seen in SEC fails-to-deliver that year. "Later ended" = of those, episodes whose fails-to-deliver presence ends before Nov 2026 (delisted, acquired or renamed). "Bars >= 20" = at least 20 Alpaca SIP daily bars with volume in that year inside the episode. Price and dollar-volume columns use the episode's median close and median daily dollar volume within the year.

| year | names | later ended | bars >= 20 | share with bars >= 20 | share of later-ended with bars >= 20 | price >= $2 | price >= $5 | >= $2 and DV >= $1M | >= $5 and DV >= $1M | >= $5 and DV >= $5M |
|---|---|---|---|---|---|---|---|---|---|---|
| 2004 | 3,552 | 2,434 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2005 | 3,951 | 2,771 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2006 | 4,441 | 3,151 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2007 | 5,112 | 3,699 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2008 | 6,080 | 4,488 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2009 | 5,865 | 4,232 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2010 | 5,699 | 3,980 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2011 | 5,512 | 3,725 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2012 | 5,345 | 3,488 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2013 | 5,349 | 3,374 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2014 | 5,364 | 3,279 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2015 | 5,383 | 3,188 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 2016 | 5,286 | 3,002 | 4,821 | 91.2% | 87.9% | 4,342 | 3,846 | 2,975 | 2,874 | 2,076 |
| 2017 | 5,239 | 2,811 | 4,839 | 92.4% | 89.5% | 4,426 | 3,915 | 3,096 | 2,978 | 2,179 |
| 2018 | 5,263 | 2,679 | 4,884 | 92.8% | 89.5% | 4,492 | 3,977 | 3,189 | 3,059 | 2,310 |
| 2019 | 5,233 | 2,485 | 4,893 | 93.5% | 90.1% | 4,391 | 3,835 | 3,086 | 2,944 | 2,206 |
| 2020 | 5,351 | 2,390 | 4,978 | 93.0% | 89.1% | 4,460 | 3,855 | 3,273 | 3,044 | 2,319 |
| 2021 | 6,334 | 2,929 | 5,979 | 94.4% | 90.7% | 5,751 | 5,142 | 4,085 | 3,812 | 2,835 |
| 2022 | 6,380 | 2,771 | 6,188 | 97.0% | 95.2% | 5,348 | 4,588 | 3,422 | 3,152 | 2,479 |
| 2023 | 6,227 | 2,364 | 5,990 | 96.2% | 92.3% | 4,866 | 4,147 | 3,147 | 2,928 | 2,287 |
| 2024 | 5,940 | 1,765 | 5,690 | 95.8% | 90.3% | 4,620 | 3,885 | 3,178 | 2,961 | 2,329 |
| 2025 | 5,950 | 1,326 | 5,670 | 95.3% | 84.3% | 4,681 | 3,867 | 3,376 | 3,096 | 2,477 |
| 2026 | 5,954 | 851 | 5,698 | 95.7% | 79.0% | 4,743 | 4,023 | 3,523 | 3,243 | 2,685 |

Pre-2016 name counts are membership only; there are no free prices for them here. 2004-2007 counts are lower partly because directory snapshots start in 2008, so classification is weaker.

### Cross-checks
- Directory snapshots, 2016 to mid-2026: 96.9%-99.4% of common stocks listed on a snapshot date are in the universe as common. Late-2026 snapshots fall off because fails-to-deliver data ends 2026-11-30.
- Known totals: about 4,000-6,000 listed US common stocks. Universe counts of 5,200-6,400 per year are in that range, so the universe is not obviously short of names, but it is not proven complete.
- Independent delisted list (a box copy of delisted listed stocks, 2016+): of 3,920 entries not labelled as warrants, units, rights, notes, preferreds or ADRs, 77.1% match a common-stock episode in this universe, and 95.6% of the matched ones have Alpaca bars near their end date. Part of the 22.9% gap is unmatched units and SPACs written without a suffix, and part is real misses. Treat delisted coverage as about 77-95%, not complete. Pending: a manual review of the unmatched entries.

## 3. Liquidity-filter survivors

Average across the first trading day of each month of distinct universe names with Alpaca bars, using the prior close and the prior 20-day median dollar volume.

| year | with bars | price >= $2 | price >= $5 | >= $2 and DV >= $1M | >= $5 and DV >= $1M | >= $5 and DV >= $5M | >= $2 and DV >= $5M |
|---|---|---|---|---|---|---|---|
| 2016 | 4,078 | 3,698 | 3,283 | 2,602 | 2,499 | 1,829 | 1,865 |
| 2017 | 4,457 | 4,085 | 3,627 | 2,946 | 2,824 | 2,087 | 2,127 |
| 2018 | 4,502 | 4,141 | 3,670 | 3,025 | 2,883 | 2,185 | 2,228 |
| 2019 | 4,494 | 4,039 | 3,543 | 2,932 | 2,784 | 2,118 | 2,172 |
| 2020 | 4,503 | 4,038 | 3,500 | 3,029 | 2,813 | 2,176 | 2,255 |
| 2021 | 5,143 | 4,906 | 4,392 | 3,634 | 3,387 | 2,580 | 2,667 |
| 2022 | 5,641 | 4,922 | 4,256 | 3,356 | 3,094 | 2,417 | 2,525 |
| 2023 | 5,346 | 4,402 | 3,740 | 3,049 | 2,831 | 2,207 | 2,285 |
| 2024 | 5,173 | 4,273 | 3,595 | 3,077 | 2,858 | 2,250 | 2,329 |
| 2025 | 5,125 | 4,281 | 3,572 | 3,201 | 2,940 | 2,364 | 2,474 |
| 2026 | 5,025 | 4,212 | 3,574 | 3,277 | 3,006 | 2,506 | 2,620 |

## 4. Gaps
- Pre-2016: membership can be built back to about 2008, but no free price source checked returns delisted non-S&P 500 prices before 2016. Pre-2016 is not usable for survivorship-safe small-cap tests.
- Delisted names missing from the universe: the independent delisted-list check finds about 23% unmatched (see above).
- Missing Alpaca histories: 4-9% of universe name-years in 2016-2020 have fewer than 20 bars; the share is higher for later-ended names in 2025-2026 (partly partial years). Some symbols have partial histories (GRUB, Silvergate SI).
- Ticker reuse and renames: handled with CUSIP episodes, but renames split one company into two symbol episodes, so yearly counts can double count a renamed company in the rename year.
- Prices are raw (unadjusted). Split adjustment uses Alpaca corporate actions; spin-offs and special distributions are not adjusted.
- NYSE/AMEX directory snapshots are sparse before 2017, so a NYSE listing that began and ended between snapshots may be classified from fails-to-deliver description only or missed.
- Classification by security name is imperfect: SPACs are kept as common stock; some foreign ordinary shares are kept.
- Fails-to-deliver presence can start after listing and end before delisting, so episode dates are approximate.

## 5. Recommended windows
- Faster ideas (1-10 day, overnight, intraday-to-close): dev 2016-2020, test 2021-Nov 2026, as the default.
- Pre-2016 is not usable (no free delisted prices). No shorter pre-2016 dev window is proposed.
- Daily ideas that would otherwise use 2005-2015 dev cannot use this universe with free prices.

## 6. Cost model validation

Spec: PREREG.md. Per side: `cost = max(0.10%, 1.5 x h + 0.10 x sigma20 x sqrt(order_$ / ADV20_$))`, where h is half the 20-day Corwin-Schultz spread at the prior close.

Sample: Alpaca SIP quotes 10:00-11:00 ET, time-weighted quoted spread; 330 sampled name-days (2 random days per year 2016-2026, 15 random universe names per day, seed 20261226); 290 with both quotes and estimators. Quoted half-spread = quoted spread / 2. The model column below excludes the impact term.

| bucket (prior 20-day median dollar volume) | n | quoted half-spread, median | CS half-spread, median | model per side (1.5 x CS half, floor 0.10%), median | model >= quoted half |
|---|---|---|---|---|---|
| all | 290 | 0.170% | 0.404% | 0.606% | 85.2% |
| < $1M | 96 | 0.725% | 0.684% | 1.027% | 60.4% |
| $1M-$5M | 43 | 0.246% | 0.544% | 0.816% | 90.7% |
| $5M-$20M | 50 | 0.117% | 0.402% | 0.602% | 98.0% |
| > $20M | 101 | 0.054% | 0.313% | 0.469% | 100.0% |

By price bucket, median quoted half-spread: < $2: 0.696%; $2-5: 0.282%; $5-10: 0.393%; $10-20: 0.174%; > $20: 0.088%.

- Spearman correlation of CS half-spread with quoted half-spread: 0.59 overall.
- Abdi-Ranaldo: median AR half-spread 0.242%, median AR/quoted ratio 0.76, Spearman 0.27. It is below the quoted half-spread on 53% of name-days, so it is not used.
- CS is conservative for liquid names but too low for names under $1M dollar volume (below quoted on 56% of those name-days). Hence the eligibility rule: prior 20-day median dollar volume >= $1M.
- With k = 1.0 the model is at or above the quoted half-spread on 94.4% of name-days with price >= $5 and dollar volume >= $1M; with k = 1.5, 97.2%.
- The model is well above the quoted half-spread for liquid names (median model 0.47% vs quoted 0.05% above $20M). That is deliberate conservatism, and it makes the cost hurdle high for fast signals.
- Pending: impact-term calibration against fills; quoted spreads at the open and close (only 10:00-11:00 ET was sampled); a larger quote sample.

## 7. Files
- PREREG.md: frozen cost spec.
- study.py: coverage, estimator summary and validation summary from box-only data.
