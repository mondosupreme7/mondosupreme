# Candidate: Post-Reconstitution Index Deletion Reversal (Overnight & 20-Day Swing)

- **Area:** 2. ETFs and index events (rebalances, Russell reconstitution, index adds and drops)
- **Screened:** 2026-12-24 13:54 ET
- **Decision:** PASS (sent to Strategy Tester, priority: true)

## Sources
- Kaitlin Hendrix, Jerry Liu, Trey Roberts, "Measuring the Costs of Index Reconstitution: A 10-Year Perspective," Dimensional Fund Advisors, July 2024 — https://www.dimensional.com/chmedia/383623/source/measuring-the-costs-of-index-reconstitution-a-10-year-perspective.pdf (saved locally in `sources/dimensional-index-reconstitution-10yr-2024.pdf`)
- Dimensional Fund Advisors, "Even Migrating Stocks Face Index Reconstitution Costs," May 15, 2025 — https://www.dimensional.com/be-en/insights/even-migrating-stocks-face-index-reconstitution-costs
- Dimensional Fund Advisors, "Measuring the Costs of Index Reconstitution: A Global Perspective," March 19, 2025 — https://www.dimensional.com/au-en/insights/measuring-the-costs-of-index-reconstitution-a-global-perspective

## Mechanism
Index-tracking funds (17.1% of S&P 500 cap, 12.9% of S&P 400, 12.8% of S&P 600, 4.8%+ of Russell 2000) demand extreme immediacy at the closing auction on effective reconstitution day to minimize tracking error. Trading volume spikes 20x–27x on reconstitution day and 83x–119x during 4:00–4:15 PM ET (closing auction) vs prior 30-day average. Forced selling of deletions (and buying of additions) pushes prices away from fundamental value; once index-fund flow completes at the effective-date close, prices mean-revert immediately overnight (Close T to Open T+1) and over the next 20 trading days (T to T+20).

## Universe
US common stocks deleted from (long-only) or added to (short leg if long-short) S&P 500, S&P MidCap 400, S&P SmallCap 600, Russell 1000, and Russell 2000, excluding M&A/corporate-action deletions and applying team liquidity gates (price >= $5, dollar volume >= $5M/$20M).
- Event counts (2014–2023, nonmigrating, Exhibit 5): 1,964 deletions (1,638 Russell 2000, 230 S&P 600, 50 S&P 400, 38 Russell 1000, 8 S&P 500) and 2,705 additions, plus ~200 Russell 2000→1000 migrating deletions. Easily clears 150 trades over 2016–2026.

## Holding Period
Two testable horizons from the same event set:
1. **20 trading days (Close T to Close T+20)** — swing reversal.
2. **1 overnight hold on deletions (Close T to Open T+1)** — closing-auction liquidity snapback.

## Data Needed (Free, 2016+)
- FTSE Russell reconstitution additions/deletions lists (publicly published each June by FTSE Russell / LSEG; semi-annual June + December starting Dec 2026) and S&P Dow Jones Indices press releases / Wikipedia S&P 500/400/600 historical constituent change logs.
- Daily OHLCV (open and close) from Yahoo Finance (2016+).

## Gross Edge Estimate per Trade (with derivation)
- **20-day post-reconstitution reversal (2014–2023, Exhibit 9 Panel C):** **+2.0% average excess** over respective index across 8 US indices excluding two tiny-sample CRSP large-cap outliers (S&P 500: -1.6%, S&P 400: -0.8%, S&P 600: -0.5%, Russell 1000G: -3.0%, Russell 1000V: -1.8%, **Russell 2000: -3.1%** across 3,460 events). In Dimensional's May 2025 follow-up, **long-only Russell 2000 migrating deletions** (R2000→R1000) rebounded **+2.0% excess** over Russell 2000 in 20 trading days. (5x–7.75x the 0.40% bar.)
- **Overnight deletion reversal (2019–2023, Exhibit 11):** **+0.63% (+62.68 bps, SE = 17.35, t = 3.61, p < 0.01)** relative to same-day nonrebalanced US stocks (day fixed effects, double-clustered SE by stock and date). After removing half the bid-ask spread bounce: **+0.47% (+46.83 bps, SE = 13.32, t = 3.52, p < 0.01)**. Directly clears the 0.40% bar in one overnight hold.

## Published OOS / Post-Publication Evidence & Decay
Entire sample is modern (2014–2023 for 20-day reversal; 2019–2023 for overnight auction reversal), well after pre-2010 S&P 500 addition alpha decayed. Dimensional's March 2025 global follow-up confirmed a 4.4% 20-day reversal across 15 indices. Caveats to test: (1) Exhibit 9 Panel B notes the 20-day reversal is stronger on additions than deletions on average, so Strategy Tester should test long-only deletions and long-deletions/short-additions separately, plus SPY-excess; (2) FTSE Russell moved to semi-annual reconstitution in December 2026, doubling event frequency.
