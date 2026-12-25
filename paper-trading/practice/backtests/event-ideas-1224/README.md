# Scout event-driven ideas: dev cost screens (2005-2015)

Simulated paper-trading research only. Dev window 2005-2015. No 2016+ returns were computed.
Each idea has its own rules file, frozen and hashed before that idea's result. The hashes below were verified unchanged after the runs.

| rules file | sha256 |
|---|---|
| RULES-splits.md | 227f30ef902e3533a078738f5414ad789114f319b0da45d6415e28423144bfd5 |
| RULES-lazyprices.md | f07d38ea286185a586745468f661eb7b3bd8e5d9ef80be2c6fe895ac97d92d2e |
| RULES-nt.md | 189ffc4e10082243f9f0ee01afa63220cbb199fa6168b26937c530dc8405ec2d |

## Verdict: none advance

- **Forward split run-up: dropped.** Both variants passed the dev cost check (S1: 153 trades, excess vs SPY +1.81%; S2: 155 trades, +0.58%). Only 72 forward splits exist in 2016+, below the 150-trade bar, and the 2016+ MDE for S1 is 2.18%, larger than its dev edge. A confirmatory test would be underpowered.
- **Lazy Prices: dropped.** Both variants passed the dev cost check (LP1: gross +0.74% per 3 months; LP2: +0.55%). Excluding cohorts formed in 2008-09, LP1 falls to +0.34% and LP2 to +0.23%, below the 0.40% floor. The 2016+ MDE for LP1 is 1.08%.
- **NT 10-K/10-Q late-filing short: FAIL.** NT1 lost 6.46% gross over 197 trades (excess vs SPY -3.09%). NT2 lost 7.98% gross over 97 trades. Estimated coverage is about 46%, and the missing-name loser bound is negative.

Details are in RESULTS.md and the per-idea RESULTS files. This folder holds summaries only: no raw data and no price data.
