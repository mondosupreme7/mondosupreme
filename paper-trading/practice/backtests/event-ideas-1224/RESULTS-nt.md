# Idea 3: NT 10-K/10-Q late-filing short, dev-only cost screen (2005-2015)
Rules: RULES-nt.md, sha256 189ffc4e10082243f9f0ee01afa63220cbb199fa6168b26937c530dc8405ec2d (verified unchanged after the run). No owner name in the rules.

Count: 6,862 first-time NT filings in dev. Count-only liquidity pass on local files found 221 liquid events, so the count gate passed.
Priced and liquid completed events: 197 (NT1). NT 10-K only: 97.

| variant | N | gross | exSPY | exRND | ctrl pct | net 0.05% | net 0.10% | net 0.15% | ex-2008-09 exSPY | pos years | LB95 exSPY | coverage | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NT1 NT 10-K or NT 10-Q | 197 | -6.46% | -3.09% | -2.52% | 0.0 | -6.56% | -6.66% | -6.76% | -1.75% (n=181) | 3/11 | -6.25% | ~46% est. | FAIL |
| NT2 NT 10-K only | 97 | -7.98% | -3.98% | -3.27% | 0.8 | -8.08% | -8.18% | -8.28% | -1.97% (n=90) | 3/11 | -8.56% | ~46% est. | FAIL |

- Short return = -(exit/entry - 1). Random control: 500 draws of same-date liquid S&P 500 members, shorted over the same dates. Control mean short return: NT1 -3.94%, NT2 -4.71%.
- Coverage: 6,071 first-time NT filings have no price in the survivorship-free set or on Yahoo (mostly delisted or no resolvable ticker). Among large accelerated filers, 376 are unpriced; applying the observed liquid rate of 61% gives about 228 missing liquid events, so estimated coverage is about 46%, below 90%. The missing-name loser bound (-100% short return) is -56.7%, negative.
- Data note: CRSP rows in the survivorship-free set have no volume. For 18 events, S&P 500 membership stood in for the ADV >= $5M test when volume was missing and price was >= $5. The same rule was used for the random control.
- Acceptance time known for 94.1% of filings; 3,027 were accepted at or after 16:00 ET and moved to the next trading day.
- No borrow fee modeled. Adding one would make the shorts worse.
- MDE of mean excess vs SPY: NT1 4.27%, NT2 6.25%.

Verdict: both variants FAIL. The short loses money gross, versus SPY, and versus random stocks.
