# RULES-lazyprices: Lazy Prices (Cohen, Malloy & Nguyen, JF 2020), dev-only cost screen (written BEFORE any Lazy Prices return was computed)
Written 2026-12-24, about 17:20 ET. Simulated paper-trading research only. Dev window only: 2005-01-01..2015-12-31.
Prices after 2015-12-31 are not loaded (parquet filter date<=2015-12-31). 2016+ stays untouched.
Before freezing, only downloads, similarity scores and a coverage count were computed. No returns.

## Data
- Prices: /workspace/survfree-data/prices.parquet, total return = adj_close. SPY from the same file.
- Membership: point-in-time S&P 500 from membership_intervals (end exclusive). Month-end formation uses the last members snapshot? No: membership on the formation trading day from intervals.
- CIK map: scratch/label_cik_all.csv (existing map plus name matches from EDGAR index). Only label CAR is unmapped.
- Filings: EDGAR submissions (10-K, 10-K405, 10-KT, 10-Q), full document text of the primary document, filing acceptance timestamps.
- Similarity: cosine similarity of raw term-count vectors (lowercase alphabetic tokens [a-z]+) between a filing and the same-form filing
  with report date 330-400 days earlier. Pairs: 31,028.

## Formation
- Formation date f = last trading day of each month, 2005-01 .. 2015-09 (the 3-month hold must end by 2015-12-31).
- Score of a stock at f = similarity of its latest 10-K/10-Q accepted at or before 16:00 ET on f, provided that filing was accepted within the prior 135 days,
  has a prior-year pair, and both documents have >= 200 distinct tokens.
- Universe: S&P 500 members on f with a score and a price on f.
- Quintiles: rank scores ascending; bottom quintile (lowest similarity = changers) and top quintile (highest similarity = non-changers), equal counts by rank (ties broken by ticker).

## Variants (2)
- LP1 long-short: long non-changers, short changers, equal-weight, entered at the close of f, held to the close of the last trading day of month f+3.
  Cohort return = long leg - short leg. Overlapping cohorts: each month a new cohort starts; reported per-cohort (3-month) returns.
- LP2 long-only: non-changers minus the equal-weight return of all S&P 500 members on f (with prices), same dates.
- Delisting/missing bars during the hold: use the stock's last available close up to the exit date (exit at last close).

## Metrics (per cohort, 3-month hold)
- gross = cohort return as defined above.
- excess vs SPY: LP1 = gross (long-short is dollar-neutral, SPY beta ~0; also report long leg - SPY); LP2 = non-changers - SPY is NOT the variant; LP2 excess vs SPY = non-changers - SPY, and the variant's own EW-relative return is reported as gross.
  Decision rule uses: LP1 gross >= 0.40%; LP2 gross (vs EW) >= 0.40% and non-changers - SPY >= 0.40%.
- Random control: 500 draws (seed 20261224). LP1: random long set and random short set of the same sizes drawn from the same scored universe at f, same dates; control = random long - random short.
  LP2: random set of the same size from the same scored universe; control = random - EW members.
  Percentile = share of draws with mean control below the strategy mean.
- Costs: LP1 pays 2 legs x 2 sides = 4 x c; LP2 pays 2 x c. c in 0.05%, 0.10%, 0.15%.
- ex-2008-09: mean gross excluding cohorts formed in 2008 or 2009.
- positive years: formation years with positive mean gross.
- LB95: month-clustered with overlap handled by Newey-West (lag 2) standard error on cohort returns: mean - 1.96*se.
- Coverage = scored member-formations / member-formations. If < 90%, missing-name loser bound.
- Trade count: cohorts, and stock-positions (sum of names in the legs). The >=150 test uses stock-positions held as trades, and cohort count is also reported.

## MDE
MDE IR = 2.80/sqrt(k), k = number of independent 3-month blocks ~ number of cohorts/3. Underpowered if > 0.8.
Count: 129 formations (2005-01..2015-09); k ~ 43; MDE IR ~ 0.43. Powered.
Coverage count: mean 93.5% of members scored (min 87.4%).

## Pass bar (all must hold, per variant)
1. >= 150 trades (stock-positions).
2. Gross >= 0.40% per 3-month cohort.
3. Excess vs SPY >= 0.40% and excess vs random >= 0.40%.
4. Net at 0.10%/side > 0.
5. ex-2008-09 > 0.
6. Positive in most years.
7. LB95 > 0.
8. Coverage >= 90%, or loser bound positive.
Each variant is a trial. No filter may rescue a failure.

## Stop
Screen ends when both variants have a verdict.
