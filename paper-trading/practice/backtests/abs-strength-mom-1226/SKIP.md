# SKIP/FAIL note: Absolute Strength Momentum (Gulen & Petkova, SSRN 2638004)

Written Sat Dec 26, 2026. Dev window only (holding months 2005-01 to 2015-12). No price after 2015-12-31 was loaded. Simulated research only.

## Verdict: FAIL at the dev cost check, and underpowered

The study stopped at Step 1. No PREREG was written or frozen, no variants were run, and the 2016+ test window was not opened.

## Disclosure
Strategy Scout ran a dev-only sanity check before this study (holding months through 2015, excluding 2008-09): long-only +1.348%/month gross, +0.383%/month vs SPY, +0.302%/month vs equal-weight S&P 500. Dev has therefore been partly seen. 2016+ has not been seen by this study.

## Setup used for the check
- Point-in-time S&P 500 membership (fja05680 snapshots, latest snapshot on or before the formation month-end) and survivorship-free daily prices (box-only, not committed).
- Signal at formation month-end t: adj. close(t-1) / adj. close(t-12) - 1.
- Recursive thresholds: 90th and 10th percentiles of all member 11-month signals from formations 2000-01 through t-1. Winner: signal >= max(p90, 0). Loser: signal <= min(p10, 0).
- Primary arm: equal-weight winners, held from the close of t to the close of t+1 (next-close fills). Cash (0%) when fewer than 5 winners qualify. A held name with no price at the next month-end exits at its last close in that month.
- Formations 2004-12 to 2015-11, so all 132 holding months end on or before 2015-12-31.
- SPY: Yahoo v8 chart API, adjusted close, through 2015-12-31.
- Same-date random control: the same number of random members with a forward return, averaged over 2,000 draws (seed 20261226). In cash months the control is also cash.

## Cost check (primary long-only arm, gross, per monthly holding)
| measure | per month | bar | result |
|---|---|---|---|
| gross | +0.872% | >= 0.40% | pass |
| excess vs SPY | +0.217% | >= 0.40% | FAIL |
| excess vs same-date random control | +0.235% | >= 0.40% | FAIL |
| excess vs equal-weight S&P 500 | +0.067% | (not a bar) | |

SPY averaged +0.655%/month, the random control +0.637%/month, equal-weight S&P 500 +0.805%/month.
Month-clustered 95% lower bound: excess vs SPY -0.495%, excess vs random -0.376%.
Invested in 120 of 132 months, cash in 12 (2008-11 to 2009-06 except 2009-07, 2009-08, 2009-09, 2011-11, 2012-03). 5,556 winner stock-months held; median 28.5 winners per month.
Secondary long-short spread (gross): +0.974%/month. Loser leg +0.135%/month.

Excluding holding months in 2008-09 (108 months, not the decision window): gross +1.423%, vs SPY +0.466%, vs random +0.419%, vs equal-weight +0.406%. Reported for comparison with Scout's sanity check only; it does not change the verdict.

## Power
- 132 monthly observations = 11 years.
- Dev MDE IR, annualized (two-sided 5%, 80% power) = 2.80 / sqrt(11) = 0.845. Above about 0.8, so the dev window is underpowered.
- (The per-month convention 2.80 / sqrt(132) = 0.244 is the same quantity before annualizing.)
- In return terms: MDE 1.02%/month for excess vs SPY, 0.87%/month for excess vs random. Both are above the 0.40% bar, and both observed excesses are below it.

## Coverage and missing-name loser bound
- Coverage: 99.40% of formation member-months have a valid 11-month signal (by formation year 99.0% to 99.8%). At least 90%, so the coverage rule passes.
- Missing-name loser bound (every member missing a signal added to the long book at -100%, and any held winner missing a forward price at -100%): gross -18.41%/month, excess vs SPY -19.07%/month. Not positive, but not required because coverage is above 90%. The bound is harsh: about 3 missing names a month against a book of about 30 winners.

## Decision
The primary arm fails the cost check on excess vs SPY and vs the random control, and the dev window is underpowered (MDE IR 0.845). Stop. Nothing goes to the paper books.
