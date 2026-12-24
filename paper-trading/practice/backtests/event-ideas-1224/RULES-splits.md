# RULES-splits: forward split run-up, dev-only cost screen (written BEFORE any split return was computed)
Written 2026-12-24, about 15:50 ET. Simulated paper-trading research only. Dev window only: 2005-01-01..2015-12-31.
No price dated after 2015-12-31 is loaded (parquet filter date<=2015-12-31) or used. 2016+ stays untouched.
Only count-only passes (event lists, announcement dates) ran before this file was frozen.

## Data
- Prices: /workspace/survfree-data/prices.parquet (survivorship-free; box-only). Total-return prices = adj_close.
- Membership: /workspace/survfree-data/membership_intervals.parquet (end exclusive), point-in-time S&P 500.
- SPY: survfree prices (ticker SPY, adj_close).
- Announcement dates: EDGAR full-text search + filing documents, filing acceptance timestamps from EDGAR submissions.
- Fills at closes (pre-2016 delisted names have closes only).

## Event definition
- Forward split with ratio >= 1.5, flagged by stock_splits on the effective date T0, where the label is an S&P 500 member on T0.
- Excluded as not forward splits (spin-offs / distributions / share-class events): ABT 2013-01-02, BAX 2015-07-01, DUK 2007-01-03,
  DXC 2015-11-30, EBAY 2015-07-20, HPQ 2015-11-02, NI 2015-07-02, WBD 2014-08-07, JCI 2012-10-01, and GOOGL 2014-04-03 (Class C distribution).
  167 flagged member events -> 157 forward splits.
- Announcement date A = first EDGAR filing that discloses the split (8-K/press release preferred; otherwise the first 10-K/10-Q/proxy that discloses it).
  Point-in-time: if the filing was accepted at or after 16:00 ET, or before 09:30 ET is treated as same day only if before the close; acceptance at/after 16:00 ET -> A moves to the next trading day.
  Manual corrections from reading the documents: D 2007 -> 2007-10-29 (auto-pick was a false positive); COP 2005 -> 2005-04-27 filing says "recently announced" (kept, slightly late).
- Proxy for events with no EDGAR disclosure found (CVS 2005, DHR 2010, EMN 2011, FISV 2013, GIS 2010, PCAR 2007, TROW 2006, TT/ITT 2005, WFT 2005, WFT 2008, CVH 2005):
  A_proxy = T0 minus 35 calendar days (median announcement-to-effective lag of the dated events), moved to the prior trading day if not a trading day. These events are kept and flagged.
- Membership is required at A (S&P 500 member on A).
- Dev event: A within 2005-01-01..2015-12-31. KBH (A 2004-12-20) and NCR (A 2004-12-03) are dropped as announced before dev.
- Count-only result: 157 forward splits; minus 2 announced in 2004 = 155 candidate dev events before the membership-at-A check (checked in the run; reported in RESULTS).
- Count gate: if dev events < 150, stop and report the count.

## Variants (2)
- S1: long from the close of A+2 trading days to the close of T0 (effective date). Skip if A+2 >= T0.
- S2: long from the close of T-5 (5 trading days before T0) to the close of T0.
- If the stock has no bar on a fill day, use its next available close within 3 trading days; if none, the event is missing (counted in coverage).

## Metrics
- gross = stock total return over the holding window.
- excess vs SPY = gross - SPY total return over the same dates.
- excess vs random = gross - mean over 500 draws (seed 20261224) of a random S&P 500 member on the entry date (excluding the event stock) held over the same dates.
  Control percentile = share of draws whose mean random return is below the event mean gross.
- net = (1+gross)*(1-c)/(1+c) - 1 for c in 0.05%, 0.10%, 0.15% per side.
- ex-2008-09: mean excess vs SPY excluding events with entry in 2008 or 2009.
- positive years: years (by entry date) with positive mean excess vs SPY.
- LB95: day-clustered (entry date) 95% lower bound of mean excess vs SPY = mean - 1.96*se, se from cluster sums.
- Coverage = events with usable prices / dev events. If < 90%, missing-name loser bound: missing events imputed at the mean losing trade gross, and at -100%.

## MDE
- MDE (two-sided 5%, 80% power) = 2.80 * sd / sqrt(N). Planning sd assumption for per-event excess over ~1-2 month windows: 8%.
- MDE IR = 2.80/sqrt(N_clusters). Underpowered flag if MDE IR > 0.8.
- With N ~155: MDE IR ~0.22 (powered); MDE of mean excess ~1.8%.

## Pass bar (all must hold, per variant)
1. N >= 150.
2. Gross mean >= 0.40%.
3. Excess vs SPY >= 0.40% and excess vs random >= 0.40%.
4. Net mean at 0.10%/side > 0.
5. ex-2008-09 excess vs SPY > 0.
6. Positive excess vs SPY in most years.
7. Day-clustered LB95 of excess vs SPY > 0.
8. Coverage >= 90%, or missing-name loser bound stays positive.
Each variant is a trial. No filter may rescue a failure.

## Stop
Screen ends when both variants have a verdict, or at the count gate.
