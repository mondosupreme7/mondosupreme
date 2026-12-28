# Area 6 Dropped Candidates — Intraday Microstructure (2026-12-24)

**Area covered:** 6. Intraday microstructure (opening and closing auctions, overnight and opening gaps, including small caps)
**Passed:** 0
**Bar:** Credible published evidence of >= 0.40% gross edge per trade (2x stressed 0.10%-per-side round trip), free data from 2016+, not decayed post-publication, not already failed/skipped.

**Already failed/skipped in this area (not re-proposed):** SPY 15:30 intraday momentum (+0.002% gross), QQQ VWAP flip (+0.005% gross), stocks-in-play 5-min ORB (-0.34R), Study 1 day-trade ORB/VWAP & SIP re-measure, Study 2 opening-gap fade/continuation, Study 4 V5 event-gap drift & V6 last-half-hour momentum, round 2 VWAP/ORB/time-of-day, catalyst gap-up with spread/dilution filters, ETF gap fills, earnings-gap continuation, plain overnight vs intraday (~0.04%/night), Thraxx order-flow pullback.

## Screened and Dropped (14 Families)

1. **Overnight-Only Momentum Leg ("A Tug of War")** — Lou, Polk & Skouras (*JFE* 2019); [Papers With Backtest replication (Dec 2026)](https://paperswithbacktest.com/strategies/a-tug-of-war-overnight-versus-intraday-expected-returns)
   - *Published / replication:* Overnight momentum leg earns +1.00%/month (t = 4.08) across ~21 daily overnight round trips = **~+0.048% gross per trade** (~5 bps/trade). PWB's 15.0%/yr post-2019 close-to-close harness actually holds plain 12-month momentum (momentum beta +1.05, t = +9.1), not close-to-open.
   - *Why dropped:* ~5 bps/trade gross is 8x below the 0.40% bar and wiped out by 20 bps/day stressed round-trip costs (21 × 20 bps = 4.20%/month).

2. **Overnight Returns, Daytime Reversals & Future Stock Returns (Monthly Tug-of-War Sort)** — Akbas, Boehmer, Jiang & Koch (*JFE* 2022); [Papers With Backtest replication (Dec 4, 2026)](https://paperswithbacktest.com/strategies/overnight-returns-daytime-reversals-and-future-stock-returns-a-higher-frequency-of-po)
   - *Published / replication:* Faded since 2020. Post-publication Sharpe above bills **-0.66** (vs S&P 500 0.50), returns **-3.2%/yr** (-0.4%/yr pre-pub), max drawdown **-66.4%**.
   - *Why dropped:* Negative returns and Sharpe post-publication.

3. **Intraday-Only Return Momentum ("Day and Night Signals")** — Barardehi, Bogousslavsky & Muravyev (SSRN 4069509, 2021/2023); [Papers With Backtest replication (Dec 23, 2026)](https://paperswithbacktest.com/strategies/what-drives-momentum-and-reversal-evidence-from-day-and-night-signals)
   - *Published / replication:* Paper reported +0.73%/month FF3 alpha (1963–2019) on 7-month intraday returns. Post-publication replication (2021–2026) **faded**: Sharpe above bills fell from 0.56 pre-pub to **-0.29** post-publication.
   - *Why dropped:* Decayed/negative post-publication Sharpe (-0.29 vs S&P 500 0.50).

4. **End-of-Day Reversal (Last 30 Minutes)** — Baltussen, Da & Soebhag (SSRN 5039009, Nov 2024); [Vidovich & Zerjal pre-registered test (arXiv:2611.09286, Nov 2026)](https://arxiv.org/abs/2611.09286); [Alpha Architect (Jul 2025)](https://alphaarchitect.com/end-of-trading/)
   - *Published / replication:* Pre-registered S&P 500 test measured to last trade before closing auction: **3.13 bps/day** (t = 7.5) in 2016–2019 and **3.05 bps/day** (t = 3.0) in 2023–2026.
   - *Why dropped:* 0.0305% gross per trade is 13x below the 0.40% bar and wiped out by 20 bps round-trip costs.

5. **Closing Auction Price Pressure & Calendar-Overlap Reversal** — Bogousslavsky & Muravyev (*JFM* 2023, [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S1386418123000502)); [Trivedi (SSRN 6818821, May 2026)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6818821)
   - *Published / replication:* Average absolute closing-auction deviation is **8.1 bps** vs average half bid-ask spread of **7.6 bps** (matches pre-close quote 68.5% of the time). Trivedi (May 2026) shows in-sample -5.0 bps fails holdout (**-1.8 bps**, t = -0.43) and 0 of 8 registered overnight reversal tests pass.
   - *Why dropped:* Sub-10 bps gross deviation (<0.08%/trade), fails holdout, and real-time MOC/NOII imbalance feeds are paid exchange data.

6. **Market Closure Overnight-Intraday Short-Term Reversal** — Bogousslavsky et al. (2019); [Papers With Backtest (Nov 24, 2026)](https://paperswithbacktest.com/strategies/market-closure-and-short-term-reversal)
   - *Published / replication:* Paper's 1.68%/day is unexecutable 9:30 opening-print bounce; executable return collapses to **0.36%/day at 9:30**, **0.11%/day at 9:31**, and **0.04%/day at 9:45**.
   - *Why dropped:* Executable gross edge (0.04%–0.11%/day) is far below 0.40%/trade and does not survive transaction costs.

7. **Overnight Drift (2:00–3:00 AM ET / Close-to-Open)** — [Boyarchenko, Larsen & Whelan (NY Fed Liberty Street Economics, Jul 1, 2026)](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/); Cliff, Cooper & Gulen (2008) via [PWB](https://paperswithbacktest.com/strategies/return-differences-between-trading-and-non-trading-hours-like-night-and-day); [Alpha Architect (Jun 2020)](https://alphaarchitect.com/trading-costs-wipe-out-the-overnight-return-anomaly/)
   - *Published / replication:* NY Fed Jul 2026 documents that the 2:00–3:00 AM ET drift (~3.7%/yr pre-2021) has **averaged close to zero since 2021**. PWB Cliff-Cooper-Gulen replication returns **0.3%/yr** post-publication (Sharpe -0.10).
   - *Why dropped:* Decayed to ~0% since 2021; ~0.04%/night gross already rejected on cost.

8. **Overnight Returns as Firm-Specific Investor Sentiment** — Aboody, Even-Tov, Lehavy & Trueman (*JFQA* 2018); [Papers With Backtest](https://paperswithbacktest.com/strategies/overnight-returns-and-firm-specific-investor-sentiment)
   - *Published / replication:* Paper reported 7.4%/yr; PWB replication **faded since 2015** to **1.1%/yr** post-publication (1.28%/yr full sample), Sharpe above bills **-0.06**.
   - *Why dropped:* Decayed post-publication (~0.09%/month gross, negative Sharpe).

9. **Return Extrapolation and Day/Night Effects** — Jones, Pyun & Wang (Apr 2024); [Papers With Backtest](https://paperswithbacktest.com/strategies/return-extrapolation-and-day-night-effects)
   - *Published / replication:* Monthly decile rebalance faded since 2024: Sharpe above bills **0.17** (vs S&P 500 0.50), returns 4.0%–5.5%/yr, max drawdown **-46.5%**.
   - *Why dropped:* Weak risk-adjusted return (Sharpe 0.17 vs 0.50 SPY), severe drawdown, marginal gross edge per monthly trade.

10. **Day & Night Expected Returns Under Overnight Information Shocks (New Tug-of-War)** — Bahcivan (Sep 2025); [Papers With Backtest (Dec 20, 2026)](https://paperswithbacktest.com/strategies/day-and-night-expected-returns-under-overnight-information-shocks-new-tug-of-war-pattern)
    - *Published / replication:* PWB 2003–2026 monthly long-short replication returns **-2.47%/yr**, Sharpe above bills **-0.14**, max drawdown **-64.2%**.
    - *Why dropped:* Negative return and Sharpe in independent replication.

11. **Overnight Reversal and Asymmetric Reaction to News** — Dangl & Salbrechter (Dec 2022); [Papers With Backtest](https://paperswithbacktest.com/strategies/overnight-reversal-and-the-asymmetric-reaction-to-news)
    - *Published / replication:* Out-of-sample 2022–2026 replication **faded since 2022**: **-2.3%/yr**, Sharpe above bills **-0.58**.
    - *Why dropped:* Negative return and Sharpe out-of-sample; relies on tagged news archive.

12. **Intraday Time Series Reversal** — Iwanaga & Sakemoto (Nov 2025); [Papers With Backtest](https://paperswithbacktest.com/strategies/intraday-time-series-reversal)
    - *Published / replication:* PWB 2010–2026 replication returns **1.5%/yr**, Sharpe above bills **0.01** (vs paper's 1.51).
    - *Why dropped:* Near-zero Sharpe (0.01) and ~0.006%/day gross return in replication.

13. **Opening Gap Fills, Breakaway Gaps & Limit-Order-Clustering Close Predictors** — Abidou (2019) via [PWB](https://paperswithbacktest.com/strategies/filling-open-price-gap-on-intraday-timeframe-a-case-study-for-djia-index-stocks); [BullishChart 15-Year Gap Study (Dec 23, 2026, 4.23M stock-days)](https://bullishchart.com/research/gap-up-vs-gap-down-study/); [Limit Order Clustering (PWB)](https://paperswithbacktest.com/strategies/can-daily-closing-prices-predict-future-movements-the-role-of-limit-order-clustering)
    - *Published / replication:* Abidou gap-fill faded since 2019 (**1.7%/yr**, Sharpe **-0.53**). BullishChart shows raw >=3% gaps have **negative median 60d excess** (-1.81% up / -1.25% down) and ~2x big-loss risk; 52w-high breakaway gaps >=3% **failed in the survivorship-free 2024–2026 audit** (-0.46% at 20d, +0.02% at 60d, -0.28% at 120d); Gap Down <=-3% above 200-SMA has negative 60d median (-1.23%) and overlaps skipped short-term reversal/Study 2. Limit-order clustering returns **-10.87%/yr** (max DD -93.3%).
    - *Why dropped:* Negative/decayed OOS excess or overlaps already-failed Study 2 & Study 4 V4.

14. **Small-Cap Parabolic Gapper Shorting (>=50% / >=100% Gaps)** — [GapperLab 5-Yr RTH Study (Nov/Dec 2026, 2022–2026)](https://gapperlab.com/blog/small-cap-gappers-rth-big-picture/)
    - *Published / replication:* 72.7%–75.3% red close rate and 36.1%–42.1% median fade from intraday high across small-cap gappers (min $1M cap, 1M vol).
    - *Why dropped:* Overlaps Strategy Tester's already-FAILED `catalyst-gap-dilution` study; heavily concentrated in sub-$5 micro-caps violating the $5 price / $5M-$20M ADV swing gates; reports medians and HOD-to-close fades rather than executable mean returns net of extreme hard-to-borrow locate fees and >200% squeeze tails.
