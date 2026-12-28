# Area 1 (Cycle 2) Dropped Candidates — 2026-12-26 11:52 ET

1. **52-Week High Momentum & Proximity (George & Hwang, JF 2004; Bhootra & Hur 2013)**
   - Sources: https://paperswithbacktest.com/strategies/52-week-high-strategy ; https://blog.tradingstudio.finance/52-week-high-proximity-us-stocks/ ; https://finlab.finance/en/blog/52-week-high-stocks-backtest ; https://streetalpha.app/backtests/52-week-high-breakout
   - Numbers: PWB Dec 2026 meta-summary of 17 backtests: median Sharpe 0.22 (vs SPY 0.65), worst DD -46.5%; Trading Studio 5.10% CAGR vs 7.94% SPY; FinLab (Nov 2026) 0/63 settings beat QQQ (19.6%) or RSP (11.6%); StreetAlpha (Nov 2026, 12,350 signals) "No edge". Dropped.

2. **Salience Theory Stock Returns (Cosemans & Frehen, JFE 2021)**
   - Source: https://paperswithbacktest.com/strategies/salience-theory-and-stock-prices-empirical-evidence
   - Numbers: PWB 1990–2026 replication: -1.72%/yr, Sharpe -0.11, max DD -53.46%. Dropped.

3. **A Tug of War: Overnight vs Intraday Momentum (Lou, Polk & Skouras, JFE 2019)**
   - Source: https://paperswithbacktest.com/strategies/a-tug-of-war-overnight-versus-intraday-dong-lou-christopher-polk-and-spyros-skouras
   - Numbers: PWB Oct 2003–Nov 2026: 5.34%/yr, Sharpe 0.30 above bills, max DD -50.6%. Trades daily close-to-open (~252 round trips/yr -> ~0.02%/trade), destroyed by 0.10%/side costs. Dropped.

4. **High-Volume Return Premium & Decoding High-Volume Momentum (Gervais, Kaniel & Mingelgrin, JF 2001; 2025 variants)**
   - Source: https://paperswithbacktest.com/strategies/decoding-high-volume-stock-momentum-disagreement-or-disposition
   - Numbers: PWB full backtest 2.6%/yr (~0.21%/mo < 0.40% bar); 20-month post-Mar 2025 burst (7.5%/yr) too short. Dropped.

5. **Intermediate / Echo Momentum 12-7 (Novy-Marx, JFE 2012; Goyal & Wahal 2013)**
   - Source: https://paperswithbacktest.com/strategies/is-momentum-an-echo
   - Numbers: PWB 1990–2026: Faded since 2013 (Sharpe 0.37 post-2013, 0.22 full), 1.61%/yr (~0.13%/mo). Dropped.

6. **Quality Minus Junk / QMJ (Asness, Frazzini & Pedersen, RAS 2019)**
   - Source: https://paperswithbacktest.com/strategies/quality-minus-junk
   - Numbers: PWB 1990–2026: Faded since 2017 (Sharpe 0.30 post-2017, 0.20 full), 0.83%/yr (~0.07%/mo). Dropped.

7. **Intangibles Investment & Asset Quality (Jagannathan, Korajczyk & Wang, Sep 2025)**
   - Source: https://paperswithbacktest.com/strategies/intangibles-investment-and-asset-quality
   - Numbers: PWB 1990–2026: 0.64%/yr, Sharpe 0.23. Dropped.

8. **Productivity Risk & Industry Momentum (Misirli 2017 / Moskowitz-Grinblatt 1999)**
   - Source: https://paperswithbacktest.com/strategies/productivity-risk-and-industry-momentum
   - Numbers: PWB 1990–2026: -0.05%/yr, Sharpe 0.06, max DD -65.78%. Dropped.

9. **Lottery Stocks / MAX & Idiosyncratic Volatility (Ang et al. 2006; Bali & Cakici 2008)**
   - Sources: https://paperswithbacktest.com/strategies/lottery-stocks ; https://paperswithbacktest.com/strategies/idiosyncratic-volatility-and-the-cross-section-of-expected-returns
   - Numbers: PWB Lottery meta-summary median Sharpe 0.14 (vs SPY 0.65); IVOL L/S 7.02%/yr (97L/98S) is not long-only viable (Strategy Tester already failed S&P 500 lowvol-quintile). Dropped.

10. **SEC Fundamentals Decile Value/Momentum (Pellegrino, Dec 2025)**
    - Source: https://paperswithbacktest.com/strategies/decile-based-quantitative-portfolio-strategies-from-sec-fundamentals-a-year-backtest-of-value-and-momentum-factors
    - Numbers: Paper Sharpe 0.44 (2009–2025), below SPY 0.65. Dropped.

11. **Value and Momentum Everywhere (Asness, Moskowitz & Pedersen 2013; Alpha Architect Nov 2026 update)**
    - Source: https://alphaarchitect.com/value-momentum-everywhere/
    - Numbers: Post-2013 through Jul 2026 HAC t-stats: US stock selection t = 0.59, "everywhere" t = 0.58 (faded post-publication). Dropped.

12. **Skewness Managed Portfolios (Gong, Lynch & Ogden, May 2026, SSRN 6913978)**
    - Sources: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6913978 ; saved PDF `/workspace/strategy-scout-research/sources/gong-2026-skewness.pdf`
    - Numbers: Sample ends Dec 2021 (no post-2021 OOS), no transaction costs or ex-2008–09 check, Momentum Sharpe improvement insignificant (t = 1.38), relies on small-cap positive-outlier tails. Dropped.

13. **Investing in Disappearing Anomalies (PWB Nov 2026)**
    - Source: https://paperswithbacktest.com/strategies/investing-in-disappearing-anomalies
    - Numbers: Still working since 2015 (Sharpe 0.89), but annual return only 3.55%/yr (~0.30%/mo < 0.40% bar). Dropped.
