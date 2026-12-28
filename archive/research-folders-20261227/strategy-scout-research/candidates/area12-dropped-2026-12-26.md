# Area 12 Screened Candidates — Dropped (2026-12-26 05:49 ET)

Area 12: Candlestick studies (published tests of candlestick patterns & candlestick-based ML / pattern-recognition studies on US stocks or ETFs).
Pass bar: credible published evidence of >= 0.40% gross edge per trade (2x stressed 0.10%/side round trip; for multi-day long holds, excess over SPY and same-date random stocks must reach >= 0.40%), free data from 2016+, >= ~150 trades in 2016+, holds ex-2008-09, prioritize cross-sectional long-only.

**Result: 0 passed, 11 dropped.**

---

## 1. Caginalp & Laurent (1998) — Three-Day Japanese Candlestick Reversal Patterns
- **Sources:**
  - Caginalp & Laurent (1998), "The Predictive Power of Price Patterns," *Applied Mathematical Finance* 5(3-4), 181–205 (https://papers.ssrn.com/sol3/papers.cfm?abstract_id=932984)
  - Papers With Backtest replication (Dec 22, 2026): https://paperswithbacktest.com/strategies/the-predictive-power-of-price-patterns
- **Mechanism:** 8 non-overlapping 3-day reversal patterns (Three White Soldiers, Three Black Crows, Three Inside Up/Down, Three Outside Up/Down, Morning/Evening Star) conditioned on a 3-day MA downtrend/uptrend.
- **Original claim:** 1992–1996 fixed 1996 S&P 500 snapshot: +0.9% gross per ~2-day long trade (36 SD).
- **Post-publication OOS evidence:** PWB Dec 2026 replication on point-in-time S&P 500 (2,135 names, 937 delisted included), Oct 2003–Nov 2026 (277 months), signal at close / fill at next open, measured spread costs: **-96.5% max drawdown (Dec 2003–Oct 2026, never recovered)**, negative in nearly every calendar year (2004–2026).
- **Long-only viability:** None; completely collapsed post-publication.
- **Why dropped:** Catastrophic OOS decay (-96.5% DD) on survivorship-free, next-open US equities.

## 2. Classic Academic US Equity Candlestick Tests (Marshall-Young-Rose 2006, Horton 2009, Lu-Shiu-Liu 2012)
- **Sources:**
  - Marshall, Young & Rose (2006), "Candlestick technical trading strategies: Can they create value for investors?" *Journal of Banking & Finance* 30(8), 2303–2323 (https://www.sciencedirect.com/science/article/abs/pii/S0378426605002116)
  - Horton (2009), "Stars, crows, and doji: The use of candlesticks in stock selection," *Quarterly Review of Economics and Finance* 49(2), 283–294 (https://www.sciencedirect.com/science/article/abs/pii/S106297690700097X)
  - Lu, Shiu & Liu (2012), "Profitable candlestick trading strategies—The evidence from a new perspective," *Review of Financial Economics* 21(2), 63–68 (https://www.sciencedirect.com/science/article/abs/pii/S1058330012000092)
- **Evidence:** Marshall et al. (2006) use an OHLC bootstrap null on DJIA stocks (1992–2002) and find candlestick strategies do not create value. Horton (2009) tests 349 US stocks and finds little value in stars, crows, and doji, contradicting Caginalp & Laurent. Lu et al. (2012) find profitability only in the **Taiwan** emerging equity market (pre-2010), not liquid US stocks.
- **Why dropped:** Null/negative evidence on US equities; Lu et al. is non-US emerging market.

## 3. Multi-Pattern Retail Candlestick Rules — Darmanin (Jul 2026)
- **Source:** Adam Darmanin (Jul 2026), "Retail Trader's Ruin: An Anatomy of Popular Signal Failure," arXiv:2607.20093 (https://arxiv.org/abs/2607.20093, https://arxiv.org/html/2607.20093v1)
- **Evidence:** Point-in-time US stocks with delisting corrections, exposure-matched benchmarks, stationary-bootstrap CIs, hierarchical Benjamini-Yekutieli control. 7-pattern candlestick family is **REFUTED** on both statistical materiality (max Cohen's |d| = 0.026 vs threshold 0.20) and economic viability (**only 1/7 sign-preserving at 5 bps round-trip**, vs 20 bps stressed round-trip).
- **Why dropped:** Statistically and economically refuted after 5 bps costs on survivorship-free US stocks.

## 4. 13–24 Classic Candlestick Patterns (Standalone & Trend/RSI-Filtered) — Bullish Chart (Dec 2026) & Quanta 72 (Dec 2025)
- **Sources:**
  - Bullish Chart (Dec 22, 2026), "Do Candlestick Patterns Actually Work? 15-Year Study of 13 Patterns," 4,419,434 liquid US stock-days, 3,885 stocks, 2011–2026, next-open entries (https://bullishchart.com/research/candlestick-patterns-study/)
  - Quanta 72 (Dec 24, 2025), "Do Candlestick Patterns Work? A Backtest of 24 Patterns Across 5,000 Stocks," 5,909 survivorship-free US tickers, 10 years (https://quanta72.substack.com/p/do-candlestick-patterns-work-a-backtest)
- **Evidence:**
  - Bullish Chart standalone 20d excess: Bullish Engulfing **-0.07%** (N=165,853), Morning Star **-0.04%** (N=72,642), Hammer **+0.05%** (N=200,203), Doji **+0.01%**, Inside Day **0.00%**, Hollow Red **+0.07%** (+0.10% 10d, +0.21% 40d), Shooting Star **-0.10%**. Even conditioned on >200-SMA + RSI<=40, best 20d excess is Hammer **+0.30%** and Hollow Red **+0.28%** (still <0.40%, and driven by 200-SMA/oversold pullback rather than candle shape).
  - Quanta 72: 23/24 patterns hug regime-matched controls; only Inverted Hammer inside a 20/50-SMA downtrend had +2.12 pp win-rate lift (54.32% vs 52.20%, N=216,793) inside an established bear regime, without overpowering trend or reaching >=0.40% excess/trade.
- **Why dropped:** Standalone shapes are near zero; even best trend+RSI filters stay below 0.40%/trade excess.

## 5. Bulkowski Candlestick Statistics, Outside Bar, Inside Day / NR7, and Pin Bar Studies
- **Sources:**
  - Bulkowski *Encyclopedia of Candlestick Charts* summary: https://sacredtraders.com/what-you-dont-know-about-candlesticks-by-thomas-n-bulkowski/
  - JorgAI (Dec 17, 2026), "Outside Bar: 26,566 Outside Days Tested on SPY and 50 Stocks": https://jorgai.com/blog/outside-bar
  - PatternsWizard (Dec 3, 2026), "Pin Bar Candlestick: 373,209 Pin Bars vs Random Candles": https://patternswizard.com/pin-bar/
  - Bullish Chart (2026), "Inside Day & NR7 Backtest (15-Year Study)": https://bullishchart.com/research/inside-day-nr7-study/
  - TraderMarkus (Oct 2026), "Inside Bar Breakout Test on S&P 500": https://tradermarkus.com/inside-bar/
- **Evidence:**
  - Outside Bar (26,566 signals): Bulkowski's 63% continuation matches ordinary non-pattern days in the same trend (no incremental edge).
  - Pin Bar (373,209 signals): next close **-0.14%** in pin-bar direction vs 0.00% random; break trade averaged **-0.05R** after costs vs -0.06R random.
  - Inside Day / NR7 (505,617 / 187,846 signals): unfiltered 20d/60d excess is **0.00%/0.00%** (Inside Day) and **+0.04%/+0.09%** (ID/NR7); S&P 500 inside-bar breakout averaged **+0.03R** vs **+0.07R** on any random day. Above-200-SMA 60d/120d lift is the 200-SMA baseline, not the coil.
- **Why dropped:** Zero incremental edge over matched random days.

## 6. SPY Single-Asset Candlestick Pattern Rankings — QuantifiedStrategies (2026)
- **Sources:**
  - https://www.quantifiedstrategies.com/candlestick-patterns-ranked-by-backtest/
  - https://www.quantifiedstrategies.com/engulfing-trading-candlestick-pattern-backtest/
- **Evidence:** Ranks 75 patterns on SPY alone (e.g., long after Bearish Engulfing +0.46% over 5 sessions, Three Outside Down +0.58% over 3 sessions).
- **Why dropped:** Single-asset SPY short-horizon mean reversion after down days (mostly SPY upward drift + dip-buying, not cross-sectional); violates the screen against SPY short-horizon MR driven by market drift and lacks >=0.40% excess over same-date random stocks.

## 7. OHLC Chart-Image CNN — Jiang, Kelly & Xiu (2023) "(Re-)Imag(in)ing Price Trends"
- **Sources:**
  - Jiang, Kelly & Xiu (2023), *Journal of Finance* 78(6), 3193–3249 (https://doi.org/10.1111/jofi.13268; PDF: https://economics.yale.edu/sites/default/files/2023-11/The%20Journal%20of%20Finance%20-%202023%20-%20JIANG%20-%20Re%25E2%2580%2590%20Imag%20in%20ing%20Price%20Trends_0.pdf)
  - Calchas review (Oct 2026): https://calchasquant.com/library/papers/re-imagining-price-trends-jiang-kelly-xiu/
- **Evidence:** 2D CNN trained on 5/20/60-day OHLC+volume+MA chart images (train 1993–2000, fixed-model OOS 2001–2019).
  - On **500 largest US stocks (Table IV, 5-day hold)**: Equal-Weight Decile 10 (Long-Only) I5/R5 = **+17%/yr** (SR 0.82) vs Deciles 5–6 avg ~9.5%/yr -> **+7.5%/yr excess / 52 = +0.144% per 5-day trade**; Value-Weight Decile 10 = **+16%/yr** vs ~7.5%/yr -> **+8.5%/yr / 52 = +0.163% per 5-day trade**. Monthly turnover is **712%–722%/mo** (~100%/wk), so 20 bps round-trip × 52 = **10.4%/yr cost**, wiping out the entire large-cap long-only excess. Even H-L on 500 largest is +12%/yr EW (+0.23%/wk) and +17%/yr VW (+0.33%/wk), both < 0.40%/trade.
  - On **monthly Table II (I5/R20, I20/R20)**: reported only Equal-Weight across **all CRSP** stocks (microcaps/delisted included: Decile 10 +21%/yr and +18%/yr vs ~10.5%–11% avg = +0.58%–0.88%/mo gross), where Table I vs Table IV showed a ~3x collapse from EW all-CRSP (+54%/yr) to liquid 500 largest (+17%/yr). No liquid-universe monthly excess >=0.40%/trade is shown.
  - **OOS gap:** Test window ends in **2019** (no post-2019 / 2020–2026 US equity OOS replication).
- **Why dropped:** On liquid US stocks (500 largest), weekly long-only excess is only +0.14%–+0.16%/trade and wiped out by 712%/mo turnover at 0.10%/side; monthly EW all-CRSP results are microcap-driven; zero post-2019 OOS evidence.

## 8. Candlestick-Image Deep Learning / CNN + Indicators — Liu & Zheng (Nov 2026) & USCLAP (Sep 2026)
- **Sources:**
  - Liu & Zheng (Nov 2026), "Do Candlestick Charts Suffice? The Incremental Economic Value of Technical Indicators in Stock Return Prediction," arXiv:2611.30584v1 (https://arxiv.org/html/2611.30584v1)
  - USCLAP 3807 (Sep 2026): https://causeweb.org/usproc/sites/default/files/usclap/2026-1/usclap%203807.pdf
- **Evidence:** Liu & Zheng (2026) tests exclusively on **1,707 Chinese A-share stocks** (2013–2025), not US equities. USCLAP 3807 grayscale candlestick CNN achieves ROC AUC **0.559** (95% CI 0.537–0.581), barely above chance, with no tradable post-cost US equity return.
- **Why dropped:** Non-US market (Chinese A-shares) or near-chance predictive accuracy.

## 9. Vision-Language Models (VLMs) Reading Candlestick Charts — Hu et al. (Apr 2026) & PWB (2026)
- **Sources:**
  - Hu et al. (Apr 2026), "Do VLMs Truly 'Read' Candlesticks? A Multi-Scale Benchmark for Visual Stock Price Forecasting," arXiv:2604.12659 (https://ar5iv.labs.arxiv.org/html/2604.12659)
  - Papers With Backtest (2026), "Vision-Language Models for Candlestick Chart Analysis": https://paperswithbacktest.com/course/vision-language-models-candlestick-charts
- **Evidence:** Benchmark study evaluating visual perception/chart-OCR errors of VLMs on candlestick images; no verified cross-sectional US equity strategy clearing >=0.40%/trade after costs.
- **Why dropped:** Perception benchmark, not a verified tradable US equity alpha.

## 10. Candlestick Shadow Factors — UBL (Soochow / Yashuo Wu Jul 2026), VIX-Shadow ULD (2025), Bulkowski Shadows
- **Sources:**
  - Yashuo Wu (Jul 26, 2026), "Candlestick or Williams? Turning Price Shadows into a Cross-Sectional Factor": https://medium.com/@yashuow/candlestick-or-williams-turning-price-shadows-into-a-cross-sectional-factor-833a36d9a536
  - *Financial Innovation* (Jan 2025), "Forecasting stock returns: the role of VIX-based upper and lower shadow of Japanese candlestick": https://link.springer.com/article/10.1186/s40854-024-00682-8
  - Bulkowski Candle Shadows: https://thepatternsite.com/Shadows.html
- **Evidence:** UBL originates in a 2023 Soochow Securities **Chinese A-share** report; Wu's Jul 2026 reconstruction flags a look-ahead timestamp bug in his initial daily diagnostic and reports no verified US equity post-cost long-only return. VIX-based ULD (*Financial Innovation* 2025) is a slow single-asset aggregate market-timing predictor (CER gain 327 bps/yr ≈ 0.27%/mo). Bulkowski's shadow stats lack survivorship-free 2016+ excess-over-SPY/random-stock proof.
- **Why dropped:** Non-US origin / unverified US alpha (UBL), slow single-asset market timing <0.40%/trade (VIX-ULD), or descriptive-only stats.

## 11. Candlestick Econometrics (News Jumps & Spot Covariance) — Bollerslev et al. (Aug 2026) & arXiv:2510.12911
- **Sources:**
  - Bollerslev, Li, Li & Zhang (Aug 2026), "Illuminating Important Economic News by Candlesticks: Optimal Testing Meets Technical Analysis," SSRN 5345475 (https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5345475)
  - arXiv:2510.12911 (Aug 2026), "Beyond Returns: A Candlestick-Based Approach to Spot Covariance Estimation" (https://arxiv.org/html/2510.12911v1)
- **Evidence:** Econometric jump/news detection (marubozu testing) and 1-minute spot covariance estimation (SPY/IBIT), not directional stock-selection strategies.
- **Why dropped:** Volatility/covariance/news-detection econometrics, not a tradable directional return edge.
