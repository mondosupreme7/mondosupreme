# Candidate: Quality-Filtered Cap-Weighted Index Deletions ("Nixed")

- **Area:** 2. ETFs and index events (rebalances, Russell reconstitution, index adds and drops)
- **Screened:** 2026-12-24 13:54 ET
- **Decision:** PASS (sent to Strategy Tester, priority: true — with explicit 2014–2023 SPY-vs-R2000V regime caveat)

## Sources
- Rob Arnott, Vitali Kalesnik, Lillian Wu, "Earning Alpha by Avoiding the Index Rebalancing Crowd," *Financial Analysts Journal*, 79(2), 76–97, 2023 — https://www.tandfonline.com/doi/full/10.1080/0015198X.2023.2173506
- Rob Arnott, Forrest Henslee, "Nixed: The Upside of Getting Dumped," Research Affiliates (via Advisor Perspectives), August 13, 2024 — https://www.advisorperspectives.com/commentaries/2024/08/13/nixed-upside-getting-dumped
- Live post-publication ETF tracker (NIXT, launched Sep 13, 2024): https://portfolioslab.com/symbol/NIXT and SPY benchmark https://portfolioslab.com/symbol/SPY

## Mechanism
Cap-weighted indexes systematically buy high (additions trade at ~2x market multiples after outperforming by +41.5% in the prior 12 months) and sell low (discretionary deletions trade at ~0.5x market multiples after lagging by >50% in the prior 12 months). Forced institutional selling creates deep-value mispricing. Removing the bottom 20% by firm quality filters out distressed/bankrupt names while capturing long-horizon mean reversion and post-liquidation liquidity recovery.

## Universe
Discretionary / market-cap deletions from the top 500 and top 1,000 US stocks (S&P 500 and Russell 1000), removing the bottom 20% by quality and applying team liquidity gates (price >= $5, dollar volume >= $5M/$20M). Live NIXT ETF holds ~208 equal-weighted positions.

## Holding Period
12 months to 5 years (annual rebalance at end of May, holding equal-weighted deletions up to 5 years or until they rejoin a top-cap index).

## Data Needed (Free, 2016+)
- S&P 500 and Russell 1000 historical deletion lists (S&P DJI press releases / Wikipedia / FTSE Russell public reconstitution files).
- SEC EDGAR 10-K XBRL annual filings for the bottom-20% quality exclusion (profitability / leverage / accruals).
- Yahoo Finance daily OHLCV (2016+).

## Gross Edge Estimate per Trade (with derivation)
- **Arnott & Henslee (2024), 1991–2023:** Broad deletions portfolio beat the market by **>5.0% per year compounded over the first 5 years** (+5.0%+/annual hold; 74x cumulative wealth 1991–2023 vs 55–65% less for S&P 500, Russell 1000, and Russell 2000 Value).
- **Arnott, Kalesnik & Wu (*FAJ* 2023):** S&P 500 discretionary deletions beat additions by **+22.0% in the 12 months post-deletion**.
- **Live post-publication OOS (NIXT, Sep 13, 2024 – Dec 24, 2026):** **+31.95% YTD 2026** vs **SPY +8.90%** (+23.05% excess over SPY); **+30.39% trailing 12M** vs **SPY +7.94%** (+22.45% excess); **+17.61% annualized** since launch ($10,000 → $14,023).

## Published OOS / Post-Publication Evidence & Decay
No structural decay in the underlying mechanism, as confirmed by live NIXT outperformance in 2026 (+23% vs SPY). **Critical regime caveat:** Arnott & Henslee (2024) explicitly note that during the 2014–2023 megacap-growth decade, deletions lagged SPY (while outperforming their small-cap value peer benchmark, Russell 2000 Value); similarly, NIXT lagged SPY in 2025 (+4.94% vs +17.72%) before surging in 2026. Strategy Tester should evaluate both SPY-excess and same-date random-stock excess across 2016–2026 and check whether the 12-month vs 5-year horizon passes the team's cost-check template.
