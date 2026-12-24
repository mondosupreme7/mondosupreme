# WCE HH cost screen (ST-39): rules written before any return was computed
Written Thu 2026-12-24, 1:37 PM ET. Research only: simulated paper money, no commits, no PRs, no messages, no trading code, rules or gates touched.
At this point only data plumbing has been done: listing price sources, PIT S&P 500 membership labels, mapping labels to CIKs, and checking XBRL tag presence. No portfolio or stock holding-period return has been computed or viewed.

## 1. Idea
Franzoni, Obrycki & Resendes, FAJ 2026, "Profitability Meets Investment: The Wealth Creation Effect in Stock Returns".
Each June, sort US non-financial common stocks independently on profitability and on investment, using NYSE 30/70 breakpoints. Hold the HH cell (top 30% on both) long-only for 12 months.

## 2. Universe (restriction stated)
- Point-in-time S&P 500 members on the June formation date, from Johnbrick123/sp500-data membership (rolling data release, box-only, never committed). This is S&P 500 names only, not the full CRSP universe. The HH cell's average size in the paper is about $6.3B, so the restriction is acceptable, but results describe large caps only.
- Prices: Johnbrick123/sp500-data prices.parquet, which includes delisted names. adj_close is split- and dividend-adjusted. Never patched from Yahoo. Prices after 2016-06-30 are dropped at load and never used.
- Exclude financials: SIC 6000-6999 (from the SEC submissions file; if missing, from the EDGAR company record). Also exclude names with no CIK mapping or no usable 10-K.
- Common stock: keep if the PIT S&P membership lists it. Dual classes: if two labels map to the same CIK at a formation, keep the one with the larger market cap.
- A name must have a price on the formation date and on the prior trading day.

## 3. Formation dates and windows
- Formation = last trading day of June, at the close. Hold to the last trading day of the next June, at the close.
- Dev formations: June 2010, 2011, 2012, 2013, 2014, 2015 (6 possible). A formation counts only if at least 50% of eligible non-financial members have the asset-based signals. Earlier Junes are expected to fail this because XBRL phase-in only finished with fiscal years ending on or after 2010-06-15.
- The last dev hold runs Jun 2015 to Jun 2016. Prices up to 2016-06-30 are used for that hold only. No return after 2016-06-30 is computed. The 2016+ test window stays untouched.

## 4. Point-in-time fundamentals (SEC EDGAR XBRL companyfacts, local bulk zip of Oct/Nov 2026)
- Fiscal year used: the latest 10-K (forms 10-K, 10-K/A, 10-KT) with filed date strictly before the formation date, whose period end is within 3 to 18 months before the formation date. Its values are taken as reported in that filing and any later 10-K/A filed before formation.
- Prior-year values: values for the period end about 12 months earlier (330-400 days), preferring the same filing (comparative figures), else the latest 10-K filed before formation.
- Only facts with filed < formation date are used.

### Asset-based (primary specification in the paper)
Cash-based operating profit (Ball et al. 2016) =
  Revenue - COGS - SG&A + R&D (0 if missing) - d(Receivables) - d(Inventory) + d(Deferred revenue current + noncurrent) + d(Accounts payable)
  Changes are current FY minus prior FY; a change is 0 if either side is missing.
  Revenue must be present. COGS: if missing, use Revenue - GrossProfit; if still missing, the name is dropped. SG&A: if missing, use Selling&Marketing + General&Admin; if still missing, use OperatingExpenses - COGS when both exist; else dropped.
  Profitability = CBOP / prior-FY total assets.
  Investment = asset growth = (AT_FY - AT_FY-1) / AT_FY-1.
Tag lists (us-gaap, first available in priority order):
- Revenue: Revenues; RevenueFromContractWithCustomerExcludingAssessedTax; RevenueFromContractWithCustomerIncludingAssessedTax; SalesRevenueNet; SalesRevenueGoodsNet; SalesRevenueServicesNet; RevenuesNetOfInterestExpense
- COGS: CostOfGoodsAndServicesSold; CostOfRevenue; CostOfGoodsSold; CostOfServices
- GrossProfit: GrossProfit
- SG&A: SellingGeneralAndAdministrativeExpense; SellingGeneralAndAdministrativeExpenses
- Selling&Marketing: SellingAndMarketingExpense; MarketingExpense. G&A: GeneralAndAdministrativeExpense
- OperatingExpenses: OperatingExpenses; CostsAndExpenses
- R&D: ResearchAndDevelopmentExpense
- Receivables: AccountsReceivableNetCurrent; ReceivablesNetCurrent; AccountsNotesAndLoansReceivableNetCurrent; AccountsReceivableNet
- Inventory: InventoryNet; InventoryGross
- Deferred revenue: DeferredRevenueCurrent (+ DeferredRevenueNoncurrent); ContractWithCustomerLiabilityCurrent (+ ContractWithCustomerLiabilityNoncurrent)
- Accounts payable: AccountsPayableCurrent; AccountsPayableAndAccruedLiabilitiesCurrent; AccountsPayableTradeCurrent
- Total assets: Assets

### Equity-based (paper's robustness check)
- Book equity = StockholdersEquity (or StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest) + deferred taxes (DeferredTaxLiabilitiesAndInvestmentTaxCredit, or DeferredIncomeTaxLiabilitiesNet if the first is missing; 0 if missing) - preferred stock (PreferredStockValue, or PreferredStockLiquidationPreferenceValue / PreferredStockIncludingAdditionalPaidInCapital if missing; 0 if missing). If no equity tag, Assets - Liabilities.
- ROE = NetIncomeLoss (fallback ProfitLoss) / prior-FY book equity. Require current and prior book equity > 0.
- Investment = (BE_FY - BE_FY-1) / BE_FY-1.

## 5. Sorts
- Market cap at formation = close (unadjusted) x shares outstanding. Shares: dei EntityCommonStockSharesOutstanding with filed < formation (latest cover-page date), summed over classes if several are reported on the same date; fallback us-gaap CommonStockSharesOutstanding.
- NYSE flag: submissions exchanges contains "NYSE" but not "NYSE American/MKT"; fallback current company_tickers_exchange; fallback CRSP identity exch==1 for suffixed labels. These are current-day exchange listings, a known approximation.
- Breakpoints: 30th and 70th percentiles of each signal among NYSE-listed eligible non-financial names with both signals.
- HH = profitability >= 70th pct AND investment >= 70th pct.

## 6. Portfolios and variants (6 total, cap 6)
Weights set at formation and held (buy-and-hold, drifting) to the next June.
- V1 (PRIMARY): asset-based HH, equal-weighted.
- V2: asset-based HH, value-weighted (formation market cap).
- V3: equity-based HH, equal-weighted.
- V4: equity-based HH, value-weighted.
- V5: V1 excluding the 10 largest market caps of the whole eligible universe at that formation.
- V6: V2 excluding the 10 largest market caps of the whole eligible universe at that formation.
Delisting or data end inside a hold: the position exits at its last available adj_close and the proceeds sit in cash (0%) until the next formation. Counted and reported.

## 7. Controls
- SPY total return over the same hold (Johnbrick adj_close).
- Same-date random-stock control: for each formation, 200 draws (seed 20261224) of the same number of names as the HH cell, drawn from the eligible non-financial universe with both signals at that formation (same weighting scheme as the variant; V5/V6 draw from the universe excluding the top-10 caps), held the same way. Report the control mean and the percentile of the HH mean within the 200 draws.
- Eligible-universe equal-weight and value-weight portfolios as descriptive references.

## 8. Costs and turnover
- One-way turnover at each June rebalance = 0.5 x sum |target weight - drifted weight|, including the initial buy (turnover 1.0 at the first formation) and a final liquidation. Cost per rebalance = 2 x one-way turnover x cost per side.
- Costs: 0.05%, 0.10% (verdict), 0.15% per side.
- Net excess = gross portfolio return - cost - SPY return, per hold; also report net excess over the random control.

## 9. Metrics reported per variant
Formations; names per year; HH mean 12-month return; excess over SPY; excess over random control; control percentile; annual turnover; net excess at 0.05/0.10/0.15%; share of HH weight in the top-5 and top-10 market caps; results excluding the top-5 and top-10 caps; per-year excess.
Cody's report metrics: total return, CAGR, max drawdown (month-end), win rate by name-hold, average win vs average loss, profit factor, trade count (name-holds), average hold (months), buy-and-hold SPY over the same span. Compounding across the dev formations.

## 10. MDE (before results)
For k annual holds, MDE of the annual information ratio (mean excess / SD of excess) at 5% two-sided, 80% power = (1.96 + 0.84) / sqrt(k) = 2.80 / sqrt(k). Also the MDE in annual excess return using an assumed 6%/yr tracking error vs SPY for a ~50-name large-cap portfolio (assumption, stated). If the dev MDE IR > 0.8, flag underpowered.

## 11. Coverage
Coverage = share of PIT non-financial member-formations with a price and both signals. If under 90%, report the missing-name loser bound.

## 12. Pass bar to advance to a prereg (all must hold, on the primary V1; other variants are reported and count as trials)
1. Gross excess per hold >= 0.40% over BOTH SPY and the same-date random control.
2. HH mean above the 95th percentile of the random control.
3. Net excess over SPY positive at 0.10% per side.
4. Excess over SPY positive in most formation years.
5. Not driven by the top-5 caps alone: V1 excess over SPY stays > 0 after removing the top-5 caps of the HH cell (reported alongside V5).
If V1 fails, no other variant is promoted on its own; at most it can be noted as a lead for a new, separately registered study.
