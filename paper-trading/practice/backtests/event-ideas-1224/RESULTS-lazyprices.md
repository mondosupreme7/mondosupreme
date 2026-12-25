# Idea 2: Lazy Prices, dev-only cost screen (2005-2015)
Rules: RULES-lazyprices.md, sha256 f07d38ea286185a586745468f661eb7b3bd8e5d9ef80be2c6fe895ac97d92d2e (verified unchanged after the run).
Full text of all 34,357 10-K/10-Q primary documents (2002-2015) was used. No subsample. 31,028 year-over-year pairs.
129 monthly cohorts formed Jan 2005 - Sep 2015, each held 3 months, so every exit falls on or before 2015-12-31.

| variant | cohorts | positions | gross per 3m | exSPY | exRND | ctrl pct | net 0.05% | net 0.10% | net 0.15% | ex-2008-09 | pos years | LB95 (NW lag 2) | coverage | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LP1 long non-changers / short changers | 129 | 24,020 | +0.74% | +0.74% (dollar-neutral) | +0.74% | 100.0 | +0.54% | +0.34% | +0.14% | +0.34% | 9/11 | +0.17% | 93.5% | PASS |
| LP2 non-changers minus EW members | 129 | 12,010 | +0.55% | +1.08% (non-changers - SPY) | +0.54% | 100.0 | +0.45% | +0.35% | +0.25% | +0.23% | 8/11 | +0.16% | 93.5% | PASS |

- LP1 legs: non-changers +3.21%, changers +2.47%, EW members +2.67%, SPY +2.13% per 3 months.
- Costs: LP1 pays 4 sides, LP2 pays 2 sides.
- Coverage is 93.5% of member-formations (minimum 87.4% in one month), so it is at least 90%.
- MDE: 129 overlapping cohorts, about 43 independent blocks, MDE IR about 0.43. Powered.
- Yearly LP1 gross: 2005 +1.33%, 2006 +0.49%, 2007 +0.39%, 2008 +2.43%, 2009 +2.58%, 2010 +0.15%, 2011 -0.45%, 2012 -0.24%, 2013 +0.03%, 2014 +0.36%, 2015 +1.20%.
- Yearly LP2 gross: 2005 +0.81%, 2006 +0.37%, 2007 +0.06%, 2008 +1.92%, 2009 +1.98%, 2010 +0.03%, 2011 -0.08%, 2012 -0.17%, 2013 -0.15%, 2014 +0.19%, 2015 +1.21%.

Caveats:
- The edge is concentrated in 2008-09. Outside those years LP1 earns +0.34% and LP2 +0.23% gross per 3 months, below the 0.40% cost-check level, though still positive.
- 2011-2013 are flat to negative.
- Similarity uses raw term counts on the full document, not the paper's exact preprocessing.

Verdict: both variants pass the dev cost bar, but the edge is weak outside 2008-09. Splits S1 is the stronger candidate.
