# Candidate: Learning-to-Rank Cross-Sectional Momentum (Poh, Lim, Zohren & Roberts, 2020/2021)

- **Date screened:** 2026-12-26 11:52 ET (Area 1 Cycle 2: equities — factors & anomalies)
- **Status:** PASS — Ranked #2 for Strategy Tester
- **Sources:**
  - Primary paper: Daniel Poh, Bryan Lim, Stefan Zohren & Stephen Roberts (Oxford-Man Institute of Quantitative Finance), "Building Cross-Sectional Systematic Strategies By Learning to Rank," arXiv:2012.07149 (Dec 2020) / *Journal of Financial Data Science* (2021) — https://arxiv.org/abs/2012.07149 (SSRN 3751012: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3751012)
  - Saved PDF: `/workspace/strategy-scout-research/sources/poh-2020-ltr.pdf`
  - Independent live replication (2000–2026): Papers With Backtest (updated Nov 2, 2026) — https://paperswithbacktest.com/strategies/building-cross-sectional-systematic-strategies-by-learning-to-rank

## Mechanism
Instead of ranking stocks with a fixed heuristic (classic 12-1 momentum) or regress-then-rank (MLP minimizing MSE), cast monthly cross-sectional stock selection as a **pairwise/listwise Learning-to-Rank (LTR)** problem using **LambdaMART** (gradient-boosted trees with `lambdarank` objective, or **RankNet/ListNet/ListMLE**). Inputs are **22 pure daily-close price features**:
1. Raw cumulative returns over 3, 6, and 12 months (3 features).
2. Volatility-normalized returns over 3, 6, and 12 months (3 features).
3. Volatility-normalized MACD indicators (Baz et al. 2015) across 3 timescale pairs at t and trailing 1, 3, 6, and 12 months (16 features).
Trained walk-forward (paper retrains every 5 years, 90/10 train/validation split with early stopping, target = 21-day-ahead cross-sectional return rank). At each month-end, buy the top decile (long-only) or long top decile / short bottom decile (L/S), inverse-volatility weighted. Directly improves on classic 12-1 momentum (which lagged on PIT S&P 500) by learning nonlinear cross-sectional ordering across multi-horizon trend features.

## Universe, Holding Period & Data Coverage
- **Universe:** Point-in-time S&P 500 constituents (paper tested CRSP NYSE share codes 10/11, price > $1; PWB live replication trades ~39 US large-cap equities).
- **Holding period & rebalancing:** Monthly rebalance at month-end, 1-month hold (132 dev months 2005–2015; 132 test months 2016–2026).
- **Data needed (free, 2016+ & pre-2016):** Daily adjusted closes + point-in-time S&P 500 membership only (`/workspace/survfree-data/`: `fja05680/sp500` + `Johnbrick123/sp500-data`). Verified 12-month price-history coverage: **99.39% in 2005–2015 (pre-2016)** and **99.58% in 2016–2026**.

## Published OOS / Post-Publication Evidence
- **Paper OOS (1985–2019, 15% target vol, before costs):**
  - **Long-only Top Decile (Exhibit 4):** LambdaMART = **20.1%/yr (Sharpe 1.232)**, RankNet = **20.2%/yr (Sharpe 1.238)**, ListMLE = **19.3%/yr (Sharpe 1.186)**, ListNet = **18.6%/yr (Sharpe 1.148)** vs Random **11.5%/yr (Sharpe 0.702)** and classic JT 12-1 **14.6%/yr (Sharpe 0.938)**.
  - **Long-Short (Exhibit 2):** LambdaMART = **35.9%/yr (Sharpe 2.156, MDD 23.1%, 76.2% positive months)** vs JT 12-1 **9.2%/yr (Sharpe 0.551)**.
- **Independent PWB Live Replication (Jan 2000–Nov 2026, long-only ~39 US large-cap equities, net of costs):**
  - Marked **Still working since 2020**: post-publication Sharpe (Dec 2020–Nov 2026) rose to **0.94** vs S&P 500 **0.65**.
  - Full-sample 2000–2026: **10.64%/yr net** (16.5x net worth), Sharpe **0.76**, Vol 14.73%, Max DD **-44.32%**.

## Gross Edge Estimate, Ex-2008–09, Decay & Event Count
- **Gross edge per trade:**
  - Paper long-only Decile 10 (gross): LambdaMART 20.1%/yr minus Random 11.5%/yr = **+8.6%/yr (+0.72%/mo gross excess over random)**; +5.5%/yr (+0.46%/mo) over classic JT 12-1. L/S LambdaMART = **+2.99%/mo gross**.
  - PWB live large-cap long-only (net): Post-publication (Dec 2020–Nov 2026) Sharpe 0.94 vs SPY 0.65 (+0.29 Sharpe spread at 14.73% vol ≈ **+4.3%/yr net = ~+0.36%/mo net**, implying **~+0.46%–0.55%/mo gross** before monthly rebalancing costs). **Key caveat for Tester:** PWB full-sample 2000–2026 net CAGR (10.64%/yr) is a narrower margin (~+2.5%/yr net) over SPY, and the paper omits transaction-cost/turnover tables, so Tester's stressed 0.10%/side cost test on PIT S&P 500 is the decisive gate.
- **Ex-2008–09:** PWB's post-publication window (Dec 2020–Nov 2026, completely outside 2008–09) is its strongest period (Sharpe 0.94 vs SPY 0.65); paper Exhibits 1 & 5 show steady compounding across 1985–2019 (L/S MDD 23.1%).
- **Decay since publication:** None — Sharpe increased from 0.76 (full 2000–2026) to 0.94 post-2020 (vs SPY 0.65).
- **2016+ trade count & method:** Monthly top-decile rebalance on PIT S&P 500 (`/workspace/survfree-data/`, 132 months 2016–2026 × ~50 top-decile stocks/mo at 99.58% coverage ≈ **~6,570 long stock-month trades**; or ~5,148 at PWB's 39-stock count) — >34x the 150-event bar.
- **Long-only viability:** Yes — native long-only in both Exhibit 4 (Decile 10: 20.1%/yr, Sharpe 1.232) and PWB's live replication (39 long-only US large-cap equities).
