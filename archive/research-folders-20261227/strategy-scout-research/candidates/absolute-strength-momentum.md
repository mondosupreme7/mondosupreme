# Candidate: Absolute Strength Momentum (Gulen & Petkova, SSRN 2638004)

- **Date screened:** 2026-12-26 (Director refill run)
- **Status:** PASS — Ranked #1 for Strategy Tester
- **Sources:**
  - Primary paper: Huseyin Gulen & Ralitsa Petkova, "Absolute Strength: Exploring Momentum in Stock Returns," SSRN 2638004 (2015; revised July 2018) — https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2638004
  - Practitioner summary: Jack Vogel (Alpha Architect, Oct 13, 2015) — https://alphaarchitect.com/absolute-strength-momentum-investing-strategy/
  - Independent live replication (2003–2026): Papers With Backtest (updated Nov 2026) — https://paperswithbacktest.com/strategies/absolute-strength-exploring-momentum-in-stock-returns

## Mechanism
Classic relative-strength cross-sectional momentum (Jegadeesh & Titman 1993) always buys the top decile and shorts the bottom decile regardless of market regime, causing severe crashes when bear-market "winners" have negative returns and beaten-down losers violently rebound (e.g., spring 2009). Gulen & Petkova define **absolute-strength** winners and losers using **recursive historical 90th and 10th percentiles** of all past 11-month returns (`t-12` to `t-2`, skipping month `t-1`), floored at 0% for winners (capped at 0% for losers). Only stocks with genuinely strong absolute trailing returns (~+46% to +54% on S&P 500) enter the winner portfolio; when too few stocks qualify during market stress, the portfolio automatically scales down / holds cash/T-bills.

## Universe, Rebalancing & Data Coverage
- **Universe:** Point-in-time S&P 500 constituents (`fja05680/sp500` membership + `Johnbrick123/sp500-data` daily adjusted closes, box path `/workspace/survfree-data/`).
- **Rebalancing / Holding Period:** Monthly rebalance at month-end, 1-month hold (132 dev months 2005–2015, 132 test months 2016–2026).
- **Pre-2016 Data Coverage (verified on `/workspace/survfree-data/`):** **99.39%** of active S&P 500 member-months in 2005–2015 have valid trailing 11-month (`t-12` to `t-2`) returns; **99.58%** in 2016–2026.

## 2016+ Event Count (Pre-Counted)
- **Method:** Month-end active S&P 500 members in `/workspace/survfree-data/` whose `ret11 = adj_close(t-1)/adj_close(t-12) - 1` meets or exceeds the recursive historical 90th percentile (warm-started from Jan 2000, floored at 0%). Zero 2016+ forward returns loaded or inspected.
- **2016–2026 Test Window:** **6,707 qualifying winner stock-month events** across **132 active months** (median 38.0 winners/month, min 2, max 299) — 44.7x the 150-event bar.
- **2005–2015 Dev Window:** **5,537 qualifying winner stock-month events** across **129 active months** (median 28.5 winners/month, min 0, max 284).

## Published OOS, Ex-2008–09 & Gross Edge Derivation
- **Paper (1965–2016):** L/S earned +2.27%/month (+2.50%/month risk-adjusted, monthly Sharpe 0.34); 2000–2016 risk-adjusted +1.86%/month.
- **Independent PWB Live Replication (Oct 2003–Nov 2026, net of costs):**
  - Verdict: **Still working since 2015** — Sharpe above T-bills **rose** from 0.39 pre-publication to **0.51 post-publication** (beating S&P 500's 0.50); annualized net return rose from 3.9%/yr to **7.3%/yr** post-publication.
  - Exact monthly means computed from PWB's 2004–2026 monthly table:
    - Full 2004–2026 (275 months): **+0.476%/month net** (+5.86%/yr).
    - **Ex-2008–09 (251 months):** **+0.535%/month net** (+6.62%/yr) — higher without 2008–09 (2008 was -7.5%, 2009 was +3.0% as the recursive threshold kept the book flat Jan–Sep 2009).
    - **2016–2026 post-publication (131 months):** **+0.608%/month net** (+7.54%/yr), corresponding to **~+0.70% to +0.80%/month gross** before commissions/spreads (1.75x–2.0x the 0.40%/trade bar).
  - Factor exposures (2007–2026, 8-ETF regression): Market beta -0.01 (t = -0.1), **Size beta -0.22 (t = -4.2)** — confirms large-cap tilt, not a small-cap artifact.
- **Decay since publication:** None; both Sharpe and annualized return strengthened post-2015.

## Long-Only Viability
- **Long-only version:** Buy equal-weight (or value-weight) qualifying Absolute Strength winners each month-end, holding cash/T-bills in crash months when fewer than 5 winners qualify.
- **Dev-only sanity check (2005–2015, strictly `<= 2015-12-31`, zero 2016+ forward returns loaded):**
  - Full dev (131 months): Long-only winner leg +0.871%/mo (+0.194%/mo vs SPY, +0.033%/mo vs EW S&P 500); L/S +0.699%/mo gross.
  - **Ex-2008–09 (107 months):** Long-only winner leg **+1.348%/mo gross** (**+0.383%/mo excess over SPY**, **+0.302%/mo excess over EW S&P 500**); L/S **+1.104%/mo gross**.
- **Note for Strategy Tester:** Test both the **long-only winner leg** (primary under long-only preference, including crash-month cash gate when <5 or <10 winners qualify) and the **long-short spread** (where the published post-2016 edge is strongest at +0.61%/mo net / ~+0.70–0.80%/mo gross).
