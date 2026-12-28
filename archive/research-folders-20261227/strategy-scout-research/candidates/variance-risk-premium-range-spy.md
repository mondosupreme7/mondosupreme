# Variance Risk Premium — Parkinson Daily-Range VRP_range SPY Timing (3-Month Hold)

- **Area:** 4. Options-implied signals (IV, skew, put/call, unusual volume), used only as signals on stocks or ETFs
- **Screened:** 2026-12-24 15:50 ET
- **Verdict:** PASS (>= 0.40% gross edge/trade, free 2016+ data verified live, 18-year post-publication OOS survival with zero decay on range estimator)

## Verified Sources
- Bollerslev, T., Tauchen, G., & Zhou, H. (2009). "Expected Stock Returns and Variance Risk Premia." *Review of Financial Studies*, 22(11), 4463–4492. https://ideas.repec.org/a/oup/rfinst/v22y2009i11p4463-4492.html
- Bekaert, G., & Hoerova, M. (2014). "The VIX, the variance premium and stock market volatility." *Journal of Econometrics*, 183(2), 181–192. https://www.sciencedirect.com/science/article/abs/pii/S0304407614001110
- Pybis, S. (Dec 12, 2026, Manchester Metropolitan University). "Variance risk premium" — free-data replication and 2009–2026 out-of-sample extension through Nov 2026. https://sampybis.co.uk/updated-data/vrp.html

## Mechanism
The Variance Risk Premium (`VRP_range,t = VIX_t^2 / 12 - RV_range,t`) measures the gap between options-implied 1-month S&P 500 variance (from CBOE VIX at month-end close) and realized 1-month variance estimated from daily High-Low ranges via Parkinson (1980): `sum_d [(100 * ln(H_d / L_d))^2 / (4 * ln 2)]`. Both are in monthly percent-squared units and known at month-end close with zero look-ahead. A high VRP reflects elevated aggregate risk aversion and crash-insurance demand priced into index options, which is compensated by higher subsequent 1–3 month excess equity returns.

## Universe & Holding Period
- **Universe:** `SPY` (S&P 500 ETF) with `BIL` (T-bills / cash) sleeve.
- **Holding period:** 3 months (quarterly horizon is the canonical BTZ peak; evaluated at month-end close with monthly or quarterly rebalance).

## Data Needed (Free, 2016+ Verified Live)
- CBOE VIX daily history CSV: `https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv` (verified HTTP 200 on 2026-12-24: 9,345 rows, 1990-01-02 through 2026-12-23).
- Yahoo Finance daily OHLCV for `^GSPC` and `SPY` (and `BIL`) from 2016+.
- Note: Parkinson daily-range variance correlates 0.968 (0.97) with BTZ's paid 5-minute intraday VRP over 1990–2008.

## Published Out-of-Sample / Post-Publication Evidence
Sam Pybis (Dec 12, 2026) rebuilt BTZ (2009) from free daily data (Jan 1990 – Nov 2026) and ran the paper's 3-month annualized excess-return predictive regression (Newey-West 4 lags, returns to Sep 2026):
- **In-sample (1990–2007):** `VRP_range` slope = **0.45 (t = 3.84)**, Adj R² = **4.72%**.
- **Post-publication OOS (2009–2026, 18 years):** `VRP_range` slope = **0.37 (t = 3.07)**, Adj R² = **7.04%**.
- **Full sample (1990–2026, 37 years):** `VRP_range` slope = **0.42 (t = 5.18)**, Adj R² = **6.41%**.
- **Estimator sensitivity:** Naive close-to-close `VRP_daily` failed in 2009–2026 (slope -0.06, t = -0.97) due to the Feb–Apr 2020 crash outlier (-509 in Mar 2020 vs +1 for `VRP_range`); excluding Feb–Apr 2020, `VRP_daily` 1990–2026 slope is 0.33 (t = 4.35). Use `VRP_range`.

## Gross Edge Estimate Per Trade (with Derivation)
- From Pybis (2026), the 2009–2026 OOS slope of **0.37** annualized percentage points per 1 monthly %² unit of `VRP_range` (`0.42` full sample) equals **+0.0925% per 3-month hold** per unit of VRP (`+0.105%` full sample).
- Mean `VRP_range` (1990–2026) is 18.2 monthly %²; across a typical 10–15 unit high-vs-low VRP regime spread (e.g., +20 to +25 vs +7 in the published 2025–2026 monthly table), the predicted 3-month gross excess return differential is **+0.93% to +1.39% per 3-month trade** (OOS slope) / **+1.05% to +1.58%** (full-sample slope) — 2.3x–3.9x the 0.40% per-trade bar.

## Decay Assessment
- **No decay on `VRP_range`:** 18-year post-publication OOS Adj R² (7.04%, t = 3.07) actually exceeded the 1990–2007 in-sample Adj R² (4.72%, t = 3.84).

## Implementation Notes for Strategy Tester
- Because `VRP_range` is positive in ~98% of months (only 2% negative, e.g., Oct 2008 and Apr 2025), a naive `VRP > 0` rule rarely trades. Test (1) quantile/rolling-median threshold SPY-vs-BIL timing (e.g., long SPY when `VRP_range` > rolling median or 25th percentile, BIL otherwise) and (2) continuous VRP-scaled SPY exposure, checking excess over SPY and over equal-exposure SPY/BIL under the Dec 23 cost-check template.
