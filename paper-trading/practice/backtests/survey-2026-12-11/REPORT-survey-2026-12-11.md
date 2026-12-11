# Strategy survey + top-3 holdout backtest (Dec 11, 2026, ET)

Paper/simulated only. Not advice. Nothing here changes a live rule, swing gate or scorecard. Pre-registration: `PREREGISTRATION-survey-2026-12-11.md` (sha256 d38aecb3…a0a2, written before any result). Scorer: `survey.py`, run once. Full numbers: `results_survey_holdout.json`. Data: Yahoo adjusted daily, ending 2023-12-29. No 2024+ data read, so the spent window was never touched.

**Verdict: all 3 FAIL. No PR opened.**

## 1. Survey
| Strategy | Source (verified) | Claimed edge | Why it might persist | Fit for free data / $1k book | Main risks | Post-publication decay |
|---|---|---|---|---|---|---|
| Time-series momentum | Moskowitz, Ooi & Pedersen, JFE 104(2) 2012 | 12-month own-return trend predicts the next month, across 58 futures | Under-reaction then over-reaction; hedger demand | Good on ETFs, but the evidence is futures, long/short, vol-scaled, diversified | Long-only on few ETFs loses most diversification; whipsaw | Trend CTAs were weak in the 2010s |
| Cross-sectional momentum | Jegadeesh & Titman, JF 1993 | Winners beat losers over 3–12 months | Under-reaction, herding | Poor: needs a point-in-time stock universe and shorts | Survivorship, crashes (2009), turnover | Weaker at short lags after publication |
| Dual momentum (GEM) | Antonacci, SSRN 2042750 (2012, rev. 2017) | Relative + absolute momentum on SPY/EFA/bonds: equity-like return with less drawdown | Same as TSMOM | Very good: 3–4 ETFs, monthly, cheap | Few decisions, whipsaw, one-asset concentration | Mostly a 1974–2011 backtest |
| RSI(2) / short-term reversal | Connors & Alvarez, *Short Term Trading Strategies That Work* (2008); Lehmann, QJE 105(1) 1990 | Buying 2–5 day dips in an uptrend reverts within days | Liquidity provision, overreaction | Good: index ETFs, daily bars | Costs eat a small edge; crowding; we tested it in stocks in Study 4 | Practitioner reports say it is weaker after 2010 |
| Volatility targeting | Moreira & Muir, JF 72(4) 2017 | Scaling by inverse variance raises Sharpe | Volatility persists but expected return doesn't rise with it | OK, but needs leverage to help returns | In-sample spanning regressions | Cederburg et al., JFE 2020: for the market, OOS Sharpe 0.42 vs 0.46 unmanaged |
| Pairs / stat-arb | Gatev, Goetzmann & Rouwenhorst, RFS 19(3) 2006 | Up to ~11%/yr on distance-matched pairs, 1962–2002 | Temporary mispricing of close substitutes | Poor: needs shorts, many stocks, tight execution | Survivorship, borrow costs, bid-ask bounce | The authors report declining profits in later years |
| Turn of month | Ariel, JFE 18 1987; Lakonishok & Smidt, RFS 1(4) 1988; McConnell & Xu (2008) | Days −1..+3 carry most of the market's return | Month-end pay and fund flows | Very good: SPY etc., 12 trades a year | Small edge per trade vs costs | McConnell & Xu found it held through 2005 |
| Overnight vs intraday | Cooper, Cliff & Gulen, SSRN 1004081 (2008); Lou, Polk & Skouras, JFE 134(1) 2019 | US equity returns come almost entirely overnight | Clientele "tug of war" | Data OK, but two fills a day | 0.10%/day in costs vs a few bp of premium | The return split is still documented, but it is not tradable at our costs |

## 2. Ranking for our setting (long-only, liquid ETFs, $1k, free data)
1. **Dual momentum (GEM)**: an ETF-only, monthly, low-cost rule with an explicit drawdown claim. It is different from the queued 5-ETF 200-day rule (relative momentum plus a bond switch).
2. **RSI(2) pullback on index ETFs**: the most-replicated short-term rule. Study 4 tested it on stocks in the spent window, not on ETFs over a long history.
3. **Turn of month**: the longest out-of-sample record, the simplest, and calendar-based, so it can't look ahead.

I excluded cross-sectional momentum and pairs (they need a point-in-time stock universe and shorts), overnight-only (costs exceed the edge), and standalone vol targeting (it failed out of sample on the market and needs leverage).

## 3. Results (holdout 2011–2023, one run)
SPY buy-and-hold over the same period: Sharpe 0.78, max drawdown 33.7%.

**S1 GEM (L=12) FAILS.** Sharpe 0.33 vs 0.78, max drawdown 39.0% vs 33.7%, total return +66% vs +378%. ΔSharpe 5th percentile −0.66 and ΔMDD 5th percentile −0.16 (both must be > 0). Mean daily return 0.021%, block CI [−0.009%, +0.049%]. Monthly profit factor 1.32, 156 holding months, 29 switches. At 0.10%: Sharpe 0.31, max drawdown 39.4%. Years positive: 8/13 (passes). Walk-forward pooled OOS Sharpe 0.57 vs SPY 0.79 (fails; 10/13 segments positive). Neighbours: L=9 Sharpe 0.33 / max drawdown 34.6%; L=15 Sharpe 0.55 / max drawdown 33.7% (both fail). **Failed conditions:** block Sharpe/MDD, CI, cost stress, walk-forward, neighbours.

**S2 RSI(2) ETF pullback (10/5/200) FAILS.** n=423 (270 days), avg hold 3.7 sessions. expR +0.056R, CI [−0.043, +0.143]. Profit factor 1.28. Mean trade return +0.16%. At 0.10%: +0.019R. With the spread proxy: −0.033R. Book Sharpe 0.23, max drawdown 16.1%, CAGR 1.2% (25% sleeves). Years positive: 8/13. Walk-forward pooled OOS +0.099R, CI [−0.014, +0.200], 9/13 segments positive (fails the +0.10R floor and the CI condition). Neighbours: E=3 gives +0.013R (< 50% of centre, fails); the others are +0.04 to +0.09R. **Failed conditions:** expR ≥ 0.20, CI, walk-forward, neighbours.

**S3 Turn of month (−1..+3) FAILS.** n=620 (only 155 distinct days, because the 4 ETFs trade together). expR +0.015R, CI [−0.087, +0.111]. Profit factor 1.06. Mean trade return +0.12% (a 4-day hold). At 0.10%: −0.019R. With the spread proxy: −0.075R. Book Sharpe 0.19, max drawdown 16.0%. Years positive: 5/13. Walk-forward pooled +0.033R, 5/13 segments positive. Neighbour b=2 gives +0.007R (fails). **Failed conditions:** expR, CI, cost stress, years, walk-forward, neighbours.

### Regime table (descriptive; SPY 20-day RV tercile cuts are 9.96% and 15.36% annualised)
| Bucket | S1 mean daily ret [CI] | SPY B&H mean daily ret | S2 mean R [CI] (n) | S3 mean R [CI] (n) |
|---|---|---|---|---|
| SPY > 200d | +0.03% [0.00, +0.06] | +0.05% | +0.056 [−0.045, 0.143] (413) | −0.005 [−0.118, 0.101] (524) |
| SPY < 200d | −0.03% [−0.17, +0.11] | +0.10% | +0.091 [−0.238, 0.380] (10) | +0.129 [−0.077, 0.340] (96) |
| Vol low | +0.01% | +0.02% | +0.096 [−0.013, 0.196] (183) | −0.089 [−0.313, 0.114] (216) |
| Vol mid | +0.05% | +0.07% | +0.080 [−0.053, 0.202] (166) | +0.043 [−0.094, 0.177] (188) |
| Vol high | 0.00% | +0.07% | −0.094 [−0.502, 0.193] (74) | +0.096 [−0.051, 0.236] (216) |
No bucket has a CI that excludes 0 in a useful direction. Selecting on these buckets now would be post-hoc.

## Algorithm (exact rules tested; none adopted, all FAILED)
Costs: 0.05% per side on traded notional, stressed at 0.10%. Data: Yahoo adjusted daily bars, 2011-01-01 to 2023-12-31 holdout, scored once. Notional R for S2 and S3 = net trade return / (2.5 × ATR14 / entry), with no stop placed.

**S1 — Global Equities Momentum (GEM), dual momentum — FAILED**
- At each month's last trading close, compute the 12-month (252-session) total return of SPY, EFA and SHY.
- If SPY return > SHY return: hold whichever of SPY and EFA has the higher 12-month return. Otherwise hold AGG.
- 100% of the book; switch at the next session's open; no trade if unchanged.
- Result: Sharpe 0.33 vs SPY 0.78; max drawdown 39.0% vs 33.7%; total return +66% vs +378%; ΔSharpe bootstrap 5th pct −0.66; 0.10% costs Sharpe 0.31; walk-forward OOS Sharpe 0.57 vs 0.79; neighbours L=9 Sharpe 0.33, L=15 0.55.

**S2 — Connors RSI(2) pullback on SPY, QQQ, IWM, DIA — FAILED**
- Entry: at close t, close > SMA(200) and Wilder RSI(2) < 10. Buy at the open of t+1 (one position per ETF).
- Exit: at a close with close > SMA(5), sell at the next open; otherwise sell at the open after 10 sessions held.
- Result: n=423, +0.056R, CI [−0.043, +0.143], PF 1.28; +0.019R at 0.10%; −0.033R with spread proxy; 8/13 years positive; walk-forward +0.099R, CI low < 0; neighbour exit SMA(3) = +0.013R.

**S3 — Turn of month on SPY, QQQ, IWM, DIA — FAILED**
- Buy at the close of the second-to-last trading day of the month; sell at the close of the 3rd trading day of the next month (holds the last day and days +1..+3).
- Result: n=620 (155 distinct days), +0.015R, CI [−0.087, +0.111], PF 1.06; −0.019R at 0.10%; 5/13 years positive; walk-forward +0.033R, 5/13 segments positive; neighbour exit at +2 = +0.007R.

## Caveats
- The R used for S2 and S3 is notional (2.5×ATR14, no stop placed), so R is small per trade. The pass/fail verdict doesn't depend on it: the mean trade returns (+0.16% and +0.12%) are barely above a 0.10% round trip, and the CIs include 0.
- Yahoo adjusted OHLC rescales the opens and highs/lows too. The CS spread proxy on adjusted daily ETF bars is biased upward, so read the spread lines as a stress test. GEM uses SHY as the T-bill proxy (BIL starts in 2007).
- S3 enters and exits at the close (MOC). In the paper book that means near-close orders.
- I used the round-2 helpers (`r2lib.clustered_ci`, `corwin_schultz`, `etf_trend.evaluate`) read-only from ``paper-trading/practice/backtests/round2/` (round-2 branch)`. I edited nothing there.
- The 2011–2023 holdout has now been looked at once for these 3 rules. Don't tune on it.
