# Run Log — 2026-12-26 Director Refill Scan

- **Timestamp:** 2026-12-26 ~10:15 AM ET
- **Trigger:** Director daily check-in (empty Tester queue; requested up to 2 passing ideas) + Strategy Tester binding constraints (>=90% free pre-2016 data coverage, monthly or faster rebalance, cross-sectional, long-only version, >=150 events in 2016+, gross edge >=0.40%/trade holding ex-2008–09).
- **Passed (1):**
  1. **Absolute Strength Momentum (Gulen & Petkova, SSRN 2638004, 2015/2018)** — 99.39% pre-2016 coverage on point-in-time S&P 500, 6,707 winner stock-month events in 2016+, PWB live replication +0.608%/mo net in 2016–2026 (+0.535%/mo net ex-2008–09, Sharpe 0.51 vs SPY 0.50, Size beta -0.22), long-only viable.
- **New Strategy Tester failure added to dropped list:**
  - Unlabeled next-day gap-ups (#451; +0.159R, LB95 -0.083R, gain concentrated in 2025Q2).
- **Top Candidates Screened and Dropped (this run):**
  1. *Decoding Inside Information (Cohen, Malloy & Pomorski 2012) / SEC Form 4 Insider Buys* — Faded post-publication: PWB Sharpe -0.14 since 2010 (0.67%/yr); Arkanum Data (Nov 2026, 24,619 Form 4 buys 2023–25) averaged -1.0% vs S&P 500 (median -6.7%).
  2. *A Trend Factor (Han, Zhou & Zhu, JFE 2016)* — Faded since 2016: PWB Sharpe -0.09 (0.93%/yr, max DD -29.5%).
  3. *Volume, Opinion Divergence & PEAD (Garfinkel & Sokobin 2003/2006)* — PWB long-only 12.35%/yr (2004–2026) trailed SPY in 2016–2025 (~12.6% vs ~14.5%) and is small-cap driven (Size beta +0.53, t = 7.6; PWB notes liquid-only loses edge).
  4. *Post-Earnings Announcement Drift — SUE & EAR (Gupta 2026; Trading Studio 2026)* — Trading Studio (157,269 events 2000–2025) shows beats drift -0.32% vs SPY at T+63 (long-only fails); Gupta (2023–26) shows Q5–Q1 spread faded from +2.6 pp (2023–24) to +0.5 pp (2025–26).
  5. *Classic 12-1 Cross-Sectional Momentum on Point-in-Time S&P 500 (Xfinlink Oct 2026; Clenow Stocks on the Move / Quanterlab)* — Point-in-time S&P 500 winners lagged EW universe by -1.67%/yr (2000–2024; +0.11%/mo in 2013–24); Clenow beat SPY only until 2014.
  6. *Barroso & Santa-Clara (2015) Volatility-Managed Momentum / Daniel & Moskowitz (2016) Momentum Crashes* — Post-2012 Sharpe 0.37 (below SPY 0.50); FidetoLabs (Jul 2026) preregistered OOS test failed to replicate the D&M interaction.
  7. *Industry-Adjusted Short-Term Reversal (Stosik & Zaremba 2026) & Decomposing STR (Da, Liu & Schaumburg 2014)* — PWB replications 2.0%/yr net (Sharpe 0.05–0.06), US edge 0.34%/mo gross (<0.40% bar).
  8. *VIX-Regime Short-Term Reversal on S&P 500 (Gyre Research, Dec 2026)* — Pre-registered 2010+ test +2.09 bp/day (t = 1.33, BH p = 0.409, not supported); 192 after-cost tests fail BH correction.
  9. *Sector Rotation Top-3 12-1 Momentum (9 Sector ETFs, PWB Oct 2026)* — +1.30%/yr over SPY (+0.11%/mo), entire advantage earned in 2000–2009; trailed SPY in 2010–2019 (10.5% vs 13.4%).
  10. *Price Momentum & Trading Volume (Lee & Swaminathan 2000) / High-Volume Momentum (Jin et al. 2025)* — L&S -4.5%/yr post-1998; Jin et al. 2.58%/yr net (~0.21%/mo < 0.40%).
  11. *Cross-Industry Supply-Chain Momentum (Menzly & Ozbas 2010, PWB Dec 2026)* — Sharpe -0.12 after costs (2004–2026), -0.18 net post-2010.
  12. *Strategic Timing of Earnings News (Michaely, Rubin & Vedrashko 2016) & Late Earnings Discount (Chen, Jiang & Zhu 2018)* — Faded since publication (-0.45%/yr and +0.94%/yr net on PWB).
  13. *Positive Weights on the Efficient Frontier (Boyle 2012) & Fact, Fiction and Momentum Investing (Asness et al. 2014)* — Long-only post-publication returns (12.7%/yr and 13.5%/yr) do not clear SPY by >=0.40%/mo (+4.8%/yr).
  14. *Time-Varying Sharpe Ratios & Market Timing (Tang & Whitelaw 2011)* — Single-asset SPY timing rule (disqualified).
