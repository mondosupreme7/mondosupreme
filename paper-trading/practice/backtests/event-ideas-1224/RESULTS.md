# Event-driven ideas: dev-only cost screens (2005-2015)
Simulated paper-trading research only. No 2016+ returns computed. Rules frozen before each idea's result; all three sha256 values verified unchanged.

| idea / variant | trades | gross | exSPY | exRND (pct) | net 0.10% | LB95 | cost check |
|---|---|---|---|---|---|---|---|
| Splits S1 ann+2 -> T0 | 153 | +2.59% | +1.81% | +1.76% (100.0) | +2.38% | +0.77% | PASS dev |
| Splits S2 T-5 -> T0 | 155 | +0.73% | +0.58% | +0.49% (97.2) | +0.52% | +0.14% | PASS dev |
| Lazy Prices LP1 long-short | 129 cohorts / 24,020 positions | +0.74% | +0.74% | +0.74% (100.0) | +0.34% | +0.17% | PASS dev |
| Lazy Prices LP2 long-only vs EW | 129 cohorts / 12,010 positions | +0.55% | +1.08% | +0.54% (100.0) | +0.35% | +0.16% | PASS dev |
| NT1 late filing short | 197 | -6.46% | -3.09% | -2.52% (0.0) | -6.66% | -6.25% | FAIL |
| NT2 NT 10-K only short | 97 | -7.98% | -3.98% | -3.27% (0.8) | -8.18% | -8.56% | FAIL |

Lazy Prices excluding cohorts formed in 2008-09: LP1 +0.34%, LP2 +0.23% gross per 3 months. Positive, but below 0.40%.

2016+ split count (count only): 77 member split flags >= 1.5, 5 spin-like, 72 forward splits, effective 2016-02-10 to 2026-11-20. Under 150, so a confirmatory split test cannot meet the 150-trade bar.

MDE for a 2016+ test (mean excess, from dev sd):
- Splits S1 with 72 events: 2.18%. S2: 0.92%. Both above or near the dev edge, and N < 150.
- Lazy Prices, about 130 cohorts, about 43 independent: LP1 1.08%, LP2 0.69%.
- NT1: about 4.3% if event counts are similar. Not worth a test after a negative dev result.

Recommendation: Lazy Prices (LP1) is the only idea that passed the dev cost bar and can reach 150 positions in 2016+. Its edge is weak outside 2008-09, so a pre-registration should keep the ex-2008-09 check. Splits passed dev but cannot reach 150 events in 2016+. NT failed.

Files: RESULTS-splits.md, RESULTS-lazyprices.md, RESULTS-nt.md, RULES-splits.md, RULES-lazyprices.md, RULES-nt.md, scratch/split_events_2016plus_count_corrected.csv, scratch/lp_results.json, scratch/nt_results.json.
