# SKIP note: R&D intensity quintile (point-in-time S&P 500, June rebalance)

Written Sat Dec 26, 2026, before any strategy, control or benchmark return for this idea was computed. Only coverage counts, filing-availability counts and price-dispersion MDE figures were computed. Simulated research only.

## Verdict: SKIP

The dev screen cannot be run on free data with adequate coverage and power. 2016+ was not used to judge the idea.

## Dev window
- Requested dev window: June rebalances 2005-2015.
- SEC EDGAR XBRL companyfacts: earliest annual 10-K/20-F fact filed is 2009-05-29. June 2005-2008 rebalances have 0% XBRL coverage; June 2009 has 0.2%.
- Recorded XBRL dev window: June rebalances 2009-2015 (as allowed by the scope clarification). Coverage there is below 90% (see below).
- XBRL coverage reaches 90% only from the June 2011 rebalance (2010 is 66.6%).

## Coverage (share of point-in-time S&P 500 members x June rebalances with a usable point-in-time R&D/revenue figure)
Usable = CIK mapped, and an annual (330-385 day) revenue figure from a 10-K/10-K/A/20-F/40-F with filed < rebalance date and period end within 550 days. Missing R&D is treated as 0, as in prereg V1, so revenue availability is the binding condition. Revenue includes standard tags plus industry revenue tags (e.g. OilAndGasRevenue, RealEstateRevenueNet). CIKs were mapped by name and ticker, with predecessor CIKs used where a later holding-company CIK does not carry the old filings.

| June rebalance | members | usable R&D/revenue | standard revenue tags only | any XBRL annual filing (upper bound) |
|---|---|---|---|---|
| 2005 | 500 | 0.0% | 0.0% | 0.0% |
| 2006 | 500 | 0.0% | 0.0% | 0.0% |
| 2007 | 500 | 0.0% | 0.0% | 0.0% |
| 2008 | 500 | 0.0% | 0.0% | 0.0% |
| 2009 | 500 | 0.2% | 0.2% | 0.2% |
| 2010 | 500 | 66.6% | 63.6% | 68.8% |
| 2011 | 500 | 94.8% | 90.6% | 96.8% |
| 2012 | 500 | 98.8% | 94.4% | 99.4% |
| 2013 | 500 | 98.4% | 94.4% | 99.4% |
| 2014 | 501 | 99.0% | 95.4% | 99.6% |
| 2015 | 502 | 99.2% | 95.8% | 100.0% |

| window | usable R&D/revenue | standard tags only | upper bound |
|---|---|---|---|
| 2005-2015 | 50.66% | 48.61% | 51.32% |
| 2009-2015 | 79.59% | 76.36% | 80.62% |
| 2010-2015 | 92.81% | 89.04% | 94.01% |
| 2011-2015 | 98.04% | 94.13% | 99.04% |

Only about 40% of members report an R&D tag in 2012-2015; the rest would be scored R&D = 0 under V1.

## Pre-2009 source
Free source: EDGAR full-text 10-K/20-F filings (EDGAR full index, 2003-2009). Share of members with a 10-K/20-F filed in the prior 550 days, any candidate CIK (document availability, an upper bound on parsed coverage): 2005 96.4%, 2006 96.4%, 2007 97.6%, 2008 98.6%, 2009 99.8%. A 40-filing sample downloaded cleanly and revenue phrases were present in 39 of 39 downloaded filings. Parsing R&D and revenue values out of pre-XBRL text/HTML was not done: it is not point-in-time XBRL, and it would not fix the power problem below. Index dates were read at month precision, which does not matter for availability.

## MDE (before any code for returns)
Two-sided 5%, 80% power: MDE IR = 2.80 / sqrt(N annual holding periods). Dispersion from dev prices only (through 2015-12-31): sd of a random S&P 500 quintile's annual return around the equal-weight universe, and sd across years of (random-quintile mean - QQQ).

| window | annual periods | MDE IR | MDE vs random quintile | MDE vs QQQ |
|---|---|---|---|---|
| 2005-2015 (needs pre-2009 text) | 11 | 0.845 | ~2.0%/yr | ~7.7%/yr |
| 2009-2015 | 7 (6 usable, 2009 has 1 scored name) | 1.06-1.14 | ~2.5%/yr | ~11.9%/yr |
| 2010-2015 | 6 | 1.144 | ~2.5%/yr | ~11.9%/yr |
| 2011-2015 | 5 | 1.253 | ~2.8%/yr | ~13.9%/yr |

Every dev window is above the ~0.8 MDE IR line, so all are underpowered. The +0.40% per annual holding bar vs QQQ is far below the MDE vs QQQ (about 8-14%/yr). The 2016-2026 quick-sample alpha vs QQQ of +0.39%/yr could not be detected on dev even if real.

## Why SKIP
1. Dev 2009-2015 usable coverage is 79.59%, below 90%, so the missing-name loser bound would be required. It was not run because the study stops at this check.
2. Even the best free dev window (2011-2015, 98% coverage) has 5 annual periods, MDE IR 1.25. Adding pre-2009 full-text parsing would give at most 11 periods, MDE IR 0.845, still above 0.8.
3. Judging on 2016+ alone is not allowed, and no data was bought.

## Other notes
- Missing-CIK loser bound: not run (no returns computed).
- Per-variant results: none. No PREREG was frozen because no dev run was made.
- Data-rule conflict: none. The scope clarification says the Dec 19 rule bans only paid pre-2016 delisted data; free pre-2016 sources (fja05680 membership, free daily prices, EDGAR) were used.
- Prices: survivorship-free box-only dataset, used only through 2015-12-31 for the dispersion estimate. Nothing from it is committed.
