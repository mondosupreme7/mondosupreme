# RULES: Intramonth momentum cycle (Nathan, Suominen & Tasa, SSRN 6426026), dev-only cost screen
Written 2026-12-24, before any strategy, control or benchmark return was computed.
Simulated paper-trading research only. Dev window only: windows whose month ends in 2005-01..2015-12.
No price dated after 2015-12-31 is loaded (parquet filter date <= 2015-12-31) or used. 2016+ stays untouched.

Before freezing, only these were computed: window counts, the count-only MDE, price-coverage counts,
market-cap coverage counts and a label-to-PERMNO match by return correlation (for A4 weights). No portfolio returns.

## Data
- Prices: /workspace/survfree-data/prices.parquet (survivorship-free S&P 500; box-only, never committed, gaps never patched from Yahoo).
  Total-return price = adj_close. Fills at closes (pre-2016 delisted names have closes only).
- Membership: /workspace/survfree-data/membership_intervals.parquet (end exclusive), point-in-time S&P 500.
- Calendar and SPY: SPY rows of the same price file (adj_close).
- Market caps for A4 only: CRSP |PRC| x SHROUT from the local CRSP daily file, slice 2003-06..2015-12 (scratch/crsp_2003_2015.parquet).
  Labels mapped to PERMNOs by daily-return correlation (scratch/permno_rematch.csv, fallback scratch/permno_map2.csv from an earlier study).

## Formation and window
- Month m: tau = last trading day of month m; tau' = last trading day of month m-1 (formation date F = tau').
- Dev months: m = 2005-01 .. 2015-12 (132 windows).
- Universe at F: S&P 500 members on F.
- Momentum signal: adj_close at the last trading day of month m-2 divided by adj_close at the last trading day of month m-13, minus 1
  (cumulative return over months -12..-2 relative to month m, skipping month m-1). A member needs both prices.
- Deciles: ranked members sorted by signal ascending, ties broken by ticker. k = floor(n_ranked / 10).
  Losers D1 = lowest k; winners D10 = highest k. Assignments fixed for the month.
- PreTOM window [tau-9, tau-4]: six daily returns. Entry at the close of tau-10, exit at the close of tau-4.
- Full-month hold (overlap check): entry at the close of tau' (F), exit at the close of tau, same deciles.
- Missing prices in a hold: if a held name has no price on the entry day, it enters at its next available close before the exit;
  if none, it is dropped and counted as missing. If a held name has no price on the exit day (delisting or gap), it exits at its last
  available close on or before the exit day (after entry). If it has no close after entry, its return is 0 and it is counted as missing.
- Leg return = weighted mean of position returns (buy-and-hold weights from entry, no rebalancing inside the window).

## Arms (4)
- A1: equal-weight long-short WML = EW(D10) - EW(D1).
- A2: loser-short only = -EW(D1).
- A3: winner-long only = EW(D10). The only directly actionable arm if the paper books are long-only.
- A4: value-weighted long-short WML = VW(D10) - VW(D1), sensitivity check. Weights = market cap at F (last CRSP cap on or before F,
  within 7 days). A decile member without a cap gets the median cap of its decile at F. Mapping rule: best-correlation PERMNO with
  corr >= 0.95 and not shared by another label; labels failing that are treated as missing caps.
Each arm is a trial. No arm may rescue another. A1 is the paper's headline; A3 is the actionable one.

## Metrics (per window, then averaged over windows)
- gross = arm return as defined above.
- SPY = SPY total return over the same entry and exit closes.
- excess vs SPY: A3 = gross - SPY. A2 = gross + SPY (= SPY - D1, losers' underperformance vs SPY).
  A1, A4 = gross (dollar-neutral, benchmark cash); gross - SPY is also reported.
- Random control: 500 draws, seed 20261224. From the ranked universe at F, draw a random set of the same size as each leg
  (disjoint sets for long-short arms), same weighting scheme (EW for A1-A3, VW for A4), same dates.
  Control = random long - random short (A1, A4); -random (A2); random (A3).
  Excess vs random = gross - mean control. Percentile = share of draws whose mean control is below the arm's mean gross.
- Costs: c per side, c in {0.05%, 0.10%}. Long leg net = (1+L)(1-c)/(1+c) - 1. Short leg net = 1 - (1+S)(1+c)/(1-c) - borrow.
  Long-short net = long-leg net + short-leg net (4 sides). A3 pays 2 sides; A2 pays 2 sides + borrow.
- Borrow on short legs: 0.5%/yr x calendar days held / 365 (general collateral). Stress: 3%/yr for the loser leg.
  Headline net at 0.10% includes 0.5% borrow; net at 0.10% + 3% borrow is reported as the borrow stress.
- LB95: month-clustered 95% lower bound of the mean excess vs SPY (one window per month) = mean - 1.96 s/sqrt(n).
- Positive years: calendar years of the window month with positive mean excess vs SPY. Most = at least 6 of 11.
- ex-2008-09: mean excess vs SPY excluding windows in 2008 and 2009 (reported).
- Trades: windows, and positions (sum over windows of names held in the arm's legs).

## Overlap check
- For each arm, full-month return FM = same arm held from close tau' to close tau.
- n_m = trading days from tau' to tau; pro-rata = (1 + FM)^(6 / n_m) - 1.
- Overlap excess = window gross - pro-rata. Also report the arm's return over the Rest days (the month outside [tau-9, tau-4]), scaled to 6 days.
- The window's excess over pro-rata survives if mean overlap excess > 0 and its month-clustered LB95 > 0.

## Coverage and loser bound
- Coverage = ranked members with usable window prices / member-formations at F, over dev windows.
- Missing-name loser bound: every missing member-formation is assumed to belong to the arm's adverse leg, and is added to that leg:
  long leg (A3, and the long leg of A1/A4): missing names imputed at -100%.
  short leg (A2, and the short leg of A1/A4): missing names imputed at +100% (the short loses 100%).
  A milder bound imputes missing names at the leg's mean losing position return (long) or mean position return among losing shorts (short).
- Coverage rule: the screen can pass only if coverage >= 90%, or the -100%/+100% loser bound of excess vs SPY stays positive.

## MDE
- MDE (two-sided 5%, 80% power) = 2.80 sd / sqrt(k), k = month clusters. MDE IR = 2.80 / sqrt(k). Underpowered if dev MDE IR > 0.8.
- Count-only result: 132 dev windows, k = 132, MDE IR 0.244. Planned 2016+ test ~130 windows, MDE IR 0.246. Powered.
- The MDE in % is computed from the dev sd after the screen and reported.

## Cost bar (all must hold, per arm)
1. Gross >= 0.40% per window.
2. Excess vs SPY >= 0.40% and excess vs random >= 0.40%.
3. Month-clustered LB95 of excess vs SPY > 0.
4. Net at 0.10%/side including 0.5%/yr borrow > 0.
5. Positive excess vs SPY in most years (>= 6 of 11).
6. Overlap excess survives (mean > 0 and LB95 > 0).
7. Coverage >= 90%, or loser bound positive.
Note: there are 132 dev windows, under 150. The later full-study bar of >= 150 trades is judged on positions and windows separately and reported.
A cost-check pass is not a pass of a pre-registered test, and nothing goes to the paper books from a cost check alone.

## Stop
Screen ends when all four arms have a verdict.
