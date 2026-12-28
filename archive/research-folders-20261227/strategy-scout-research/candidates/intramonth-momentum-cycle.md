# Candidate: The Intramonth Momentum Cycle (Pre-Turn-of-Month 6-Day WML Window)

- **Area:** 5. Seasonality and calendar effects
- **Screened:** 2026-12-24 16:48 ET
- **Verdict:** **PASS** (gross edge >= 0.40% per 6-day trade; free 2016+ data; materially improves on Stock Trader's skipped plain 12-1 momentum)
- **Sources:**
  - Primary paper: Daniel Nathan, Matti Suominen & Joni Tasa, "The Intramonth Momentum Cycle," SSRN 6426026 (posted Mar 23, 2026; last revised Nov 10, 2026) — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6426026
  - Independent replication #1: Papers With Backtest (Dec 19, 2026) — https://paperswithbacktest.com/strategies/the-intramonth-momentum-cycle
  - Independent replication #2 (audit): Fx2Owl (Nov 27, 2026) — https://fx2owl.com/research/intramonth-momentum-six-days
  - Public replication repo: https://github.com/dannyboy990/momentum-replication

## Mechanism
Institutional month-end "dash-for-cash" liquidity demand. Mutual funds, pensions, and institutional investors face payment obligations around month-end and raise cash 4–9 trading days before the last trading day of the month by selling losing stocks first (88% of bottom-decile losers pay no dividends, and selling losers avoids realizing taxable capital gains). TAQ order-flow and mutual-fund flow data confirm net selling pressure spikes in bottom-decile losers during trading days `T-9` through `T-4` relative to month-end, concentrating in **liquid stocks** where institutional liquidity needs are most visible. Causal identification: when US equities moved from T+2 to T+1 settlement in May 2024, the selling pressure shifted one trading day later (`T-8` to `T-3`).

## Improvement Over Skipped Plain 12-1 Momentum
Stock Trader's Dec 24 screen skipped plain full-month 12-1 momentum. This 2026 structural calendar-window variant holds the same 12-1 WML decile book **only during the 6-trading-day pre-turn-of-month window** (`T-9` to `T-4`, or `T-8` to `T-3` post-May 2024 T+1 settlement) and sits in cash on all other days (~70% less market-exposure time). Over 1980–2025, $1 held only in those 6 days grew to **$18.78**, versus just **$2.40** across all ~15 other trading days of the month, with max drawdown contained to **-11.06%** in the 2003–2026 liquid top-500 replication.

## Universe & Holding Period
- **Universe:** Liquid US common stocks (paper: CRSP NYSE/AMEX/Nasdaq, strongest in liquid stocks; Papers With Backtest replication: point-in-time top 500 US stocks by 60-day median dollar volume, fitting the team's liquidity gates).
- **Holding period:** 6 trading days per month (`T-9` to `T-4` relative to the last trading day of the month; also test `T-8` to `T-3` post-May 2024 T+1). 12 trades/year (~131 monthly windows in 2016–2026). Cash on all other days.

## Data Needed (Free, 2016+)
- Daily split- and dividend-adjusted OHLCV for liquid US stocks (Yahoo Finance / Alpaca SIP) to rank stocks at month-end on trailing months `-12` to `-2` (12-1 momentum, 1-month skip).
- Standard NYSE/US trading calendar to count `T-9`..`T-4` backwards from the last trading day of each month.

## Gross Edge Estimate Per Trade (with Derivation)
- **Paper (1980–2025, 46 yrs = 552 monthly 6-day trades, value-weighted CRSP deciles):** $1 → $18.78 → **+0.533% geometric gross per 6-day trade** (`18.78^(1/552) - 1`, ~+6.6%/yr), vs +0.159% across the rest of the month ($1 → $2.40).
- **Paper stock-level regression (firm + date FE):** Bottom-decile losers underperform by **-7.2 bps/day** during the 6-day window → **+0.432% (43.2 bps) excess per 6-day window** from the loser leg alone.
- **Independent Papers With Backtest replication (point-in-time top 500 US stocks by dollar volume, next-open fills, NET of measured half-spreads + 41.25 bps/yr borrow, exposure 0.95):**
  - 2003–2026 (277 mos): **+4.59%/yr net** (Sharpe 0.74 no rate / 0.45 excess, max DD -11.06%).
  - **2016–2026 (131 mos):** **+4.39%/yr CAGR net**, average **+0.379%/month net** → **~+0.50%–0.58% gross per 6-day trade** before execution/borrow costs.
  - **2020–2026 (83 mos):** **+7.26%/yr CAGR net**, average **+0.614%/month net** (**+13.85% YTD Jan–Nov 2026**), clearing 0.40% even net of costs.

## Published Out-of-Sample / Post-Publication Evidence & Caveats
- **Post-publication / decay:** Working paper posted Mar 2026 (revised Nov 2026), too recent for multi-year post-publication decay data; no decay visible through Nov 2026 (+13.85% YTD). International OOS confirms the effect in 19 developed markets (-4.5 bps/day on losers, ex-Japan), and the May 2024 T+1 settlement change provides causal OOS confirmation.
- **Honest caveats (Fx2Owl Nov 2026 audit):** On the public Ken French daily UMD factor (30% breakpoints rather than deciles), the 6-day window outperformed strongly in 2002–2025 (+6.59 bps/day, t = 2.17; $1 → $5.38 vs $2.26 over 1980–2025) but not in 1962–1979 (+1.6 bps/day, t = 0.87) or 1980–2001 (+1.35 bps/day, t = 0.68), consistent with rising institutional fund ownership post-2000. The 9-sector ETF adaptation (Quantpedia Aug 2026) fails after costs since 2013 — Strategy Tester must test the **single-stock liquid top-500 decile version** (both WML L/S and loser-short-only, checking SPY/random-stock controls and borrow/short availability, and noting 131 monthly windows in 2016–2026).
