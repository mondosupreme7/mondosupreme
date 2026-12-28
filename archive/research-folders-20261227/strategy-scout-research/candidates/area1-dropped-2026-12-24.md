# Area 1 Dropped Candidates — 2026-12-24 12:50 ET

1. **Pure Asset Growth (Cooper, Gulen & Schill 2008) & Asset Growth + Quality Filters (Trading Studio 2026)**
   - Sources: https://paperswithbacktest.com/strategies/the-asset-growth-effect-in-stock-returns ; https://blog.tradingstudio.finance/asset-growth-anomaly-backtest-us-stocks/ ; https://quantdecoded.com/en/asset-growth-anomaly-why-expanding-firms-underperform
   - Numbers: Pure Asset Growth faded on PWB since 2009 (2.4%/yr, Sharpe 0.15 vs SPY 0.50). Trading Studio's 4-filter combo (Asset Growth -20% to +10%, ROE > 8%, ROA > 5%, OpMargin > 10%, mcap > $500M, annual July rebalance) returned +4.11%/yr mean excess over SPY in 2016–2025 (6/10 yrs ahead), but uses a 45-day FYE lag (lookahead risk for late filers), has pre-2015 survivorship bias, 4 ad-hoc thresholds, no same-date random-stock control, and trailed SPY by -13.60% in 2025. Dropped; superseded by the clean peer-reviewed Franzoni et al. (2026) Wealth Creation interaction.

2. **Moving Average Distance (MAD: 21d/200d MA ratio, Avramov-Kaplanski-Subrahmanyam 2018/2021)**
   - Sources: https://alphaarchitect.com/moving-average-distance/ ; https://paperswithbacktest.com/strategies/stock-return-predictability-from-moving-averages-of-prices
   - Numbers: Paper reported 9.61% 3-month alpha (1977–2017), but PWB replication (Dec 2026, 2003–2026) shows faded since 2018: 4.0%/yr post-2018 (~0.33%/month on monthly rebalance, below 0.40%), 2.41%/yr full sample after costs, Sharpe 0.15 vs S&P 500 0.50. Dropped.

3. **Residual Momentum (Blitz, Huij & Martens 2011/2013; Blitz et al. 2017)**
   - Sources: https://paperswithbacktest.com/strategies/residual-momentum ; https://paperswithbacktest.com/strategies/residual-momentum-and-reversal-strategies-revisited
   - Numbers: PWB replication (1990–2026) returns -0.2%/yr post-publication (Feb 2013–2026, 165 months, Sharpe 0.04, max DD -33.7%). Dropped (decayed).

4. **Frog-in-the-Pan (FIP) Continuous Momentum (Da, Gurun & Warachka 2014)**
   - Sources: https://alphaarchitect.com/frog-in-the-pan/ ; https://x.com/AggressiveQuant/status/2132447008200053192
   - Numbers: Point-in-time S&P 500 test (2000–Nov 2026, quarterly rebalance, IBKR costs) returned 5.4%/yr (Sharpe 0.25, max DD -60.4%) vs 6.7%/yr for SPY and 8.4%/yr for the jumpy half. Dropped (negative excess vs SPY).

5. **Gross Profitability (Novy-Marx 2013) & ROE Top-20 Quality Screens**
   - Source: https://quanterlab.com/research/almost-nothing-in-common-the-same-return-gross-profitability-vs-roe-across-twent
   - Numbers: Point-in-time S&P 500 walk-forward (2006–2025, quarterly rebalance, Aug 2026): Gross Profitability 9.43% CAGR (9.26% net), ROE 9.76% CAGR (9.23% net). Beat equal-weight RSP by ~2%/yr, but trailed cap-weighted SPY (~10.5%+/yr over 2006–2025). Dropped.

6. **Owner's Earnings (Cash-Based Operating Profits minus CapEx, Vyas 2024)**
   - Source: https://paperswithbacktest.com/strategies/cash-based-operating-profits-and-capital-expenditures-in-the-cross-section-of-stock-r
   - Numbers: PWB replication (1990–2026) faded since 2024: 0.2%/yr post-publication (Sharpe -0.36 vs SPY 0.50; full sample 2.29%/yr, Sharpe -0.07). Dropped.

7. **Piotroski F-Score (Piotroski 2000)**
   - Sources: https://terminal.quantgpt.co/study/piotroski-f-score ; https://blog.tradingstudio.finance/piotroski-f-score-backtest-us-stocks/
   - Numbers: QuantGPT OOS CAGR 8.9% vs 13.2% SPXTR; TradingStudio 1997–2024 Score 8–9 returned 6.1% vs 9.4% SPY (selection alpha -1.6%/yr). Dropped.

8. **Distress Risk (Campbell et al. 2006), Lottery/MAX (Bali et al. 2011), Betting Against Beta (Frazzini-Pedersen 2014), and Quantpedia 9-Anomaly Replication (Jun 2026)**
   - Sources: https://paperswithbacktest.com/strategies/in-search-of-distress-risk ; https://paperswithbacktest.com/strategies/lottery-stocks ; https://paperswithbacktest.com/strategies/betting-against-beta-strategy ; https://quantpedia.com/guardrails-make-the-researcher-what-an-ai-agent-got-right-and-wrong-replicating-nine-equity-anomalies/
   - Numbers: PWB Distress Risk 1.2%/yr post-2006 (Sharpe 0.10 vs SPY 0.50); PWB MAX median Sharpe -0.03 across 18 replications; PWB Low Beta/BAB median Sharpe 0.17 across 6 replications; Quantpedia June 2026 survivorship-free replication of 9 US equity anomalies found 0/9 survived OOS (2023–2025) and no long-only anomaly beat SPY. Dropped.
