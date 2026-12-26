# Absolute Strength Momentum: results

Verdict: FAIL at the dev cost and power check (Step 1). See SKIP.md for the full check. No PREREG, no variants, no 2016+ test.

## Primary arm, long-only winners, dev holding months 2005-01 to 2015-12
Swing-style metrics. Net columns charge a full round trip (both sides) in every invested month, an upper bound that ignores names carried over between months.

| metric | gross | net 0.05%/side | net 0.10%/side | net 0.15%/side |
|---|---|---|---|---|
| total return | +149.81% | +121.55% | +96.48% | +74.24% |
| CAGR | 8.68% | 7.50% | 6.33% | 5.18% |
| max drawdown | -49.35% | -49.56% | -49.76% | -49.96% |
| win rate (months > 0) | 52.27% | 52.27% | 52.27% | 52.27% |
| average win / average loss (month) | +4.92% / -4.39% | +4.81% / -4.49% | +4.71% / -4.58% | +4.60% / -4.68% |
| profit factor | 1.514 | 1.450 | 1.389 | 1.330 |
| trade count | 5,556 winner stock-months over 132 months | | | |
| average hold | 1 month | | | |
| worst losing streak | 5 months, 2011-05 to 2011-09, -22.98% | | -23.74% | |

Buy and hold over the same period: SPY +110.74% total, 7.01% CAGR. Equal-weight S&P 500, compounded monthly: +144.01% total, 8.45% CAGR.
The deepest run was 2008-07 to 2008-10 (4 losing months, -49.35%), which is also the max drawdown.
Monthly holds run through earnings; that is inherent to the design and was not adjusted.

## Per-variant table
None. The study stopped before PREREG.

## Mean monthly return by holding year (gross, primary arm)
| year | strategy | SPY | excess vs SPY | excess vs random | invested months |
|---|---|---|---|---|---|
| 2005 | +2.000% | +0.421% | +1.579% | +1.308% | 12 |
| 2006 | +0.695% | +1.245% | -0.550% | -0.557% | 12 |
| 2007 | +1.493% | +0.453% | +1.039% | +1.394% | 12 |
| 2008 | -4.301% | -3.573% | -0.728% | -0.911% | 10 |
| 2009 | +1.087% | +2.161% | -1.075% | -0.275% | 4 |
| 2010 | +1.723% | +1.316% | +0.407% | -0.149% | 12 |
| 2011 | -0.257% | +0.251% | -0.508% | -0.468% | 11 |
| 2012 | +1.921% | +1.287% | +0.635% | +0.698% | 11 |
| 2013 | +3.128% | +2.388% | +0.740% | +0.478% | 12 |
| 2014 | +1.076% | +1.084% | -0.008% | -0.088% | 12 |
| 2015 | +1.029% | +0.173% | +0.856% | +1.156% | 12 |

Excess vs SPY was positive in 6 of 11 years.

## Files
study.py runs the cost check (no arguments) and the metrics (--metrics). It reads box-only local data that is not committed.
