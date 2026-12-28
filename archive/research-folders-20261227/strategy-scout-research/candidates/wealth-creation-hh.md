# Candidate: Wealth Creation Effect — Long-Only HH (High Cash-Based Operating Profitability x High Asset Growth)

- **Status:** PASS (sent to Strategy Tester, queued #1 in `research/idea-queue.md`)
- **Screened:** 2026-12-24 12:50 ET (Rotation Area 1: equities of every size, style and sector — factors and anomalies)
- **Primary Source:** Francesco Franzoni, Daniel Obrycki, Rafael Resendes, "Profitability Meets Investment: The Wealth Creation Effect in Stock Returns," *Financial Analysts Journal*, pp. 78–110, published online July 1, 2026: https://www.tandfonline.com/doi/full/10.1080/0015198X.2026.2683330
- **Mechanism:** Corporate-finance NPV interaction. Standard investment factors (CMA / Asset Growth) penalize all asset growth indiscriminately, while profitability factors (RMW) reward profitability regardless of reinvestment. When profitability exceeds the cost of capital, scaling investment creates value. Sorting independently on Profitability (30/70 NYSE breakpoints) x Investment (30/70 NYSE breakpoints) isolates value-creating compounders (HH) from value-destroying growers (LH).
- **Universe:** US non-financial common stocks (NYSE/AMEX/Nasdaq, ex-SIC 6xxx). Paper's HH cell averages $6.3B market cap per firm (~$29B estimated long-only capacity). Easily compatible with team liquidity gates (price >= $5, dollar volume >= $5M/$20M).
- **Holding period:** 12 months (annual rebalance at end of June using prior fiscal-year 10-K filings; ~70% annual one-way turnover).
- **Data needed (free, 2016+):**
  - Primary (asset-based): SEC EDGAR 10-K XBRL annual filings for Cash-Based Operating Profitability (Ball et al. 2016: `REVT - COGS - XSGA + XRD - dRECT - dINVT + d(DRC+DRLT) + dAP` scaled by lagged `AT`) and Asset Growth (`dAT / lagged AT`), plus Yahoo Finance daily OHLCV (2016+).
  - Simpler robustness check (equity-based): SEC EDGAR 10-K XBRL for ROE (`IB / lagged Book Equity`) and Book Equity Growth (`dBE / lagged BE`), plus Yahoo Finance daily OHLCV.
- **Gross edge estimate per trade & derivation:**
  - Long-only HH cell (asset-based, Table 5): Fama-French 5-factor alpha = **+45 bps/month (t = 6.82)** -> **+5.40% per 12-month annual hold** (12 x 0.45%), or ~+7.7% per round-trip at 70% annual turnover.
  - Long-only HH cell (equity-based, Table 5): FF5 alpha = **+23 bps/month (t = 4.76)** -> **+2.76% per 12-month annual hold**.
  - Full long-short WC factor `0.5*(HH+LL) - 0.5*(HL+LH)` (Table 4 & Transaction Costs): FF5 gross alpha **+25.4 bps/month** (+3.05%/yr; net +20.3 bps/mo), q5 gross alpha **+31 bps/month** (+3.72%/yr; net +25.5 bps/mo), break-even one-way transaction cost **109 bps/side (2.18% round-trip)** — more than 5x the 0.40% gross-edge bar and 10x the 0.10%/side stressed cost.
- **Published out-of-sample / post-publication evidence & decay:**
  - Published July 1, 2026 on July 1963–December 2024 US equities; no multi-year post-publication track record yet (2025–2026 is true out-of-sample).
  - Within-sample rolling 60-month FF5 alpha (Figure 1) was near zero during the 2010s and strengthened back into positive/significant territory in the 2020s (upward trend at end of sample).
  - Strategy Tester should verify raw excess over SPY and over same-date random stocks on survivorship-free 2016–2026 data, and check concentration in mega-cap tech (Table 6 shows Amazon 10/10 yrs, Meta 9/10, Alphabet 8/10, Nvidia 7/10, Microsoft 5/10 in 2015–2024).
