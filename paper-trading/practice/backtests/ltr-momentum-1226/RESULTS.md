# Learning-to-Rank Cross-Sectional Momentum: results

Verdict: FAIL at the dev cost check (Step 1). No PREREG, no variants, and the 2016+ test window was not opened or loaded.

Idea: Poh, Lim, Zohren & Roberts, "Building Cross-Sectional Systematic Strategies By Learning to Rank" (arXiv 2012.07149), from Strategy Scout's queue (rank #2). Simulated research only. Written Sat Dec 26, 2026.

## Setup
- Universe: point-in-time S&P 500 (fja05680 membership snapshots, latest snapshot on or before the formation month-end). Survivorship-free daily prices, box-only and not committed.
- Features: the paper's 22 daily-close features. Raw returns over 63, 126 and 252 days; the same returns divided by (daily EWMA vol, span 63) x sqrt(horizon); Baz et al. vol-normalized MACD for (8,24), (16,48), (32,96) at t and lagged 21, 63, 126 and 252 days (15), plus the Baz composite signal at t.
- Model: LightGBM lambdarank with library defaults (100 rounds, learning rate 0.1, 31 leaves), no search and no early stopping. Label: decile (0-9) of the 21-trading-day forward return within that month's members. Each month is one query.
- Walk-forward: expanding window from formation 1996-01, retrained at the 2000-12, 2005-12 and 2010-12 month-ends. A training month is used only if its 21-day label had ended by the retrain date.
- Portfolio: at each month-end, long the top decile of model scores (N - floor(0.9 N) names, median 49), inverse-vol weighted (1 / daily EWMA vol, span 63), held close to close for one month. A held name with no next month-end price exits at its last close that month (22 such exits).
- Controls: SPY (Yahoo v8 chart API, adjusted close, through 2015-12-31); same-date random control = the same number of random eligible members, inverse-vol weighted, averaged over 2,000 draws (seed 20261226); plain 12-1 momentum top decile (P(t-1)/P(t-12) - 1), inverse-vol weighted, as a reference.
- Dev guard: no price dated after 2015-12-31 was loaded.

## Gate a: coverage (point-in-time members at formation month-ends, by holding year)
Feature coverage = members with all 22 features. Price coverage = members with a close on the formation day.

| holding year | price % | feature % |
|---|---|---|
| 1996 | 100.00 | 96.05 |
| 1997 | 100.00 | 92.85 |
| 1998 | 100.00 | 97.70 |
| 1999 | 100.00 | 98.42 |
| 2000 | 100.00 | 97.55 |
| 2001 | 100.00 | 96.22 |
| 2002 | 100.00 | 96.38 |
| 2003 | 100.00 | 97.38 |
| 2004 | 100.00 | 98.82 |
| 2005 | 100.00 | 99.13 |
| 2006 | 100.00 | 98.33 |
| 2007 | 100.00 | 97.80 |
| 2008 | 100.00 | 97.05 |
| 2009 | 100.00 | 97.18 |
| 2010 | 99.98 | 98.15 |
| 2011 | 100.00 | 98.77 |
| 2012 | 99.98 | 98.45 |
| 2013 | 100.00 | 97.53 |
| 2014 | 100.00 | 97.41 |
| 2015 | 99.98 | 97.83 |

1996-2015: price 99.998%, features 97.45%. 2005-2015: price 99.995%, features 97.97%. Both above 90%, so the coverage rule passes.
Missing-name loser bound (members without complete features, about 11 a month, added to the book at -100%): gross -17.49%/month. Not positive, but not required because coverage is above 90%. The bound is harsh for a book of about 49 names.

## Gate b: power and dev window choice
Chosen before any return was computed, using coverage and MDE only: dev = 1996-2015.
The first model is trained on 1996-2000, so the OOS holding months are 2001-02 to 2015-12 (179 months, 14.92 years).

| option | OOS months | MDE IR (annualized) |
|---|---|---|
| 1996-2015 window, OOS 2001-02..2015-12 | 179 | 0.725 |
| 2005-2015 window, OOS months inside it (trained from 1996) | 132 | 0.845 |
| 2005-2015 only, burn-in inside the window (OOS from 2010-02) | 71 | 1.152 |

MDE IR = 2.80 / sqrt(years), two-sided 5%, 80% power. The chosen window is at or below 0.8, so it is not underpowered. In return terms the MDE is 0.90%/month for excess vs SPY and 0.84%/month for excess vs random, both above the 0.40% bar.

## Gate c: cost check, OOS holding months 2001-02 to 2015-12 (179 months), gross
| measure | LTR top decile | bar | result |
|---|---|---|---|
| gross per month (portfolio) | +0.805% | >= 0.40% | pass |
| gross per stock-month (equal-weight mean of held names) | +0.663% | >= 0.40% | pass |
| excess vs SPY | +0.327% | >= 0.40% | FAIL |
| excess vs same-date random control | -0.006% | >= 0.40% | FAIL |

SPY averaged +0.477%/month, the random control +0.811%/month, equal-weight eligible members +0.796%/month.
Month-clustered 95% lower bound: excess vs SPY -0.301%, excess vs random -0.595%.
LTR beat SPY in 50.8% of months and the random control in 44.1%.

Reference, plain 12-1 momentum top decile: gross +0.748%/month, excess vs SPY +0.271% (LB95 -0.177%), excess vs random -0.063% (LB95 -0.484%).

Information only, not decision windows: excluding 2008-09 holding months, LTR excess vs SPY +0.267%, vs random -0.046%. On 2005-2015 holding months alone, excess vs SPY +0.061%, vs random -0.091%.

Net of costs (full round trip every month, an upper bound): at 0.05%/side, LTR +0.704%/month, +0.227% vs SPY, -0.107% vs random.

## Mean monthly return by holding year (gross)
| year | LTR | 12-1 | SPY | random | LTR - SPY | LTR - random |
|---|---|---|---|---|---|---|
| 2001 | +1.545% | +0.371% | -1.363% | +0.276% | +2.908% | +1.269% |
| 2002 | -3.170% | -0.667% | -1.849% | -0.939% | -1.321% | -2.231% |
| 2003 | +4.879% | +2.440% | +2.139% | +2.587% | +2.741% | +2.292% |
| 2004 | +1.006% | +1.816% | +0.871% | +1.327% | +0.134% | -0.321% |
| 2005 | +0.694% | +1.626% | +0.421% | +0.644% | +0.273% | +0.051% |
| 2006 | +0.784% | +0.537% | +1.245% | +1.341% | -0.461% | -0.557% |
| 2007 | -0.913% | +0.534% | +0.453% | +0.205% | -1.367% | -1.119% |
| 2008 | -6.517% | -4.098% | -3.573% | -3.349% | -2.944% | -3.169% |
| 2009 | +6.542% | +1.068% | +2.161% | +2.872% | +4.380% | +3.669% |
| 2010 | +2.470% | +1.777% | +1.316% | +1.696% | +1.154% | +0.774% |
| 2011 | -0.291% | -0.013% | +0.251% | +0.376% | -0.543% | -0.668% |
| 2012 | +1.674% | +1.100% | +1.287% | +1.311% | +0.388% | +0.363% |
| 2013 | +3.567% | +2.816% | +2.388% | +2.539% | +1.179% | +1.027% |
| 2014 | +0.765% | +1.078% | +1.084% | +1.218% | -0.319% | -0.453% |
| 2015 | -0.901% | +0.806% | +0.173% | +0.016% | -1.074% | -0.917% |

LTR excess vs SPY was positive in 8 of 15 years, and excess vs random in 7 of 15.

## Swing-style metrics, LTR top decile, dev OOS 2001-02 to 2015-12
Costs charge a full round trip every month, an upper bound that ignores names carried over.

| metric | gross | net 0.05%/side | net 0.10%/side | net 0.15%/side |
|---|---|---|---|---|
| total return | +147.00% | +106.50% | +72.64% | +44.31% |
| CAGR | 6.25% | 4.98% | 3.73% | 2.49% |
| max drawdown | -74.26% | -74.79% | -75.31% | -75.83% |
| win rate (months > 0) | 54.19% | 52.51% | 52.51% | 50.84% |
| average win / average loss (month) | +5.97% / -5.30% | +6.05% / -5.21% | +5.94% / -5.30% | +6.03% / -5.21% |
| profit factor | 1.332 | 1.285 | 1.240 | 1.196 |
| trade count | 8,844 stock-months over 179 months | | | |
| average hold | 1 month | | | |
| worst losing streak | 5 months, 2007-11 to 2008-03, -28.89% | | -29.59% | |

Buy and hold over the same period: SPY +98.10% total, 4.69% CAGR. Equal-weight eligible members, compounded monthly: +227.38% total, 8.28% CAGR.
The max drawdown ran from the 2007-05 peak to the 2009-02 trough.
Reference 12-1 top decile, gross: total +210.05%, CAGR 7.88%, max drawdown -50.89%, profit factor 1.508.
No stops are used, so the gap-through-stop audit does not apply. Monthly holds run through earnings; the earnings-exit variant was not run because the study stopped at the dev gate.

## Sanity check on the model
Mean monthly Spearman correlation of the model score with the 21-day forward return: +0.002. By score decile, the mean 21-day forward return runs from +0.65% (bottom) to +0.85% (top), with the middle deciles near +1.0%. The score correlates negatively with 3-month return (-0.29) and the MACD composite (-0.32), so with default settings the model leans mildly contrarian rather than momentum-like. The labels are not inverted (the top score decile beats the bottom), and the result is reported as run.

## Decision
Coverage passes and the chosen dev window is powered (MDE IR 0.725), but the cost check fails: excess vs SPY +0.327%/month and excess vs the random control -0.006%/month, both below 0.40%, with negative lower bounds. Stop. No PREREG, no 2016+ test, and nothing goes to the paper books.

## Files
study.py runs the pipeline: --features, --gates, --models, --cost, --metrics. It reads box-only local data that is not committed. Large outputs (parquet, csv, json, model files) are gitignored.
