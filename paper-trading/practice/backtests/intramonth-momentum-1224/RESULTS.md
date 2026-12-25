# Intramonth momentum cycle (Nathan, Suominen & Tasa, SSRN 6426026): dev cost screen, 2005-2015
Simulated research only. Dev window only; no price after 2015-12-31 was loaded or used.
RULES.md frozen read-only at 19:14 ET, sha256 63dbeabbc80fb706d7c4a191ac56f4a6df25248f5b09d6ee98c2c69a5308bc48.
No strategy, control or benchmark return was computed before the freeze (only counts, coverage, MDE count and the PERMNO match).

## Setup (per RULES.md)
- Point-in-time S&P 500, survivorship-free prices (box-only). 12-1 momentum (months -12..-2) ranked at the prior month-end; deciles k = floor(n/10), about 49 names per leg.
- Window [tau-9, tau-4]: enter at the close of tau-10, exit at the close of tau-4 (six daily returns). 132 windows, 2005-01..2015-12.
- A4 weights: CRSP |PRC| x SHROUT at formation; 98.4% of member-formations have a mapped cap; 206 decile slots lacked a cap and got the decile median.

## MDE
- Count-only, before returns: 132 dev windows (month clusters), MDE IR 0.244; planned 2016+ test about 130 windows, MDE IR 0.246. Below 0.8, so powered.
- In % of excess per window (dev sd): A1 1.06%, A2 0.94%, A3 0.37%, A4 1.11% for a 2016+ test.

## Coverage and loser bound
- Coverage 99.22% of 66,045 member-formations (65,533 covered). By year 98.65%..99.63%. Passes the >= 90% coverage rule.
- Missing-name loser bound (-100% long / +100% short, all missing names in the adverse leg), mean excess vs SPY:
  A1 -13.94%, A2 -6.94%, A3 -7.01%, A4 -13.94%. Harsh: about 4 missing names per window against about 49-name legs.
- Milder bound (missing names at the leg's mean losing position return): A1 -0.20%, A2 -0.12%, A3 -0.09%, A4 -0.20%.

## Results per arm (per window)
| arm | windows / positions | gross | excess vs SPY | excess vs random (pct) | net 0.10% incl. 0.5% borrow | net 0.10% + 3% borrow | LB95 | positive years | verdict |
|---|---|---|---|---|---|---|---|---|---|
| A1 EW long-short | 132 / 12,918 | +0.539% | +0.539% | +0.538% (100.0) | +0.127% | +0.066% | -0.202% | 9/11 | FAIL |
| A2 loser-short only | 132 / 6,467 | +0.483% | +0.323% | +0.296% (100.0) | +0.272% | +0.210% | -0.334% | 8/11 | FAIL |
| A3 winner-long only | 132 / 6,451 | +0.056% | +0.216% | +0.243% (100.0) | -0.144% | -0.144% | -0.044% | 7/11 | FAIL |
| A4 VW long-short (sensitivity) | 132 / 12,918 | +0.914% | +0.914% | +0.908% (100.0) | +0.502% | +0.441% | +0.136% | 10/11 | PASS (dev cost bar) |

SPY over the same windows averaged -0.160%.
Excess vs SPY: A3 = gross - SPY; A2 = SPY - D1; A1 and A4 = gross (dollar-neutral). Gross - SPY: A1 +0.699%, A2 +0.643%, A4 +1.074%.
ex-2008-09 excess vs SPY: A1 +0.650%, A2 +0.397%, A3 +0.254%, A4 +0.862%.
Net at 0.05%/side incl. 0.5% borrow: A1 +0.327%, A2 +0.371%, A3 -0.044%, A4 +0.702%.
Win rate: A1 59.8%, A2 51.5%, A3 55.3%, A4 65.2%.
Compounded net at 0.10% over 132 windows, and max drawdown: A1 +3.9%, -38.2%; A2 +14.4%, -48.5%; A3 -23.8%, -47.1%; A4 +68.9%, -25.4%.
Worst windows: 2008-09 (A1 -21.8%, A2 -21.5%), 2008-11 (A3 -13.7%), 2009-03 (A4 -18.7%). Momentum-crash rebounds in losers.

Failed checks:
- A1: LB95 -0.202% (not above 0); overlap LB95 -0.156%.
- A2: excess vs SPY +0.323% and vs random +0.296% (both under 0.40%); LB95 -0.334%; overlap LB95 -0.214%.
- A3: gross +0.056%, excess vs SPY +0.216%, vs random +0.243% (all under 0.40%); net 0.10% -0.144%; LB95 -0.044%; overlap excess -0.100%.
- A4: none.

## Overlap check (window gross minus pro-rata full-month 12-1 hold)
| arm | window gross | full-month | pro-rata | overlap excess | overlap LB95 | rest-of-month scaled to 6 days |
|---|---|---|---|---|---|---|
| A1 | +0.539% | +0.201% | -0.005% | +0.544% | -0.156% | -0.282% |
| A2 | +0.483% | -0.439% | -0.212% | +0.695% | -0.214% | -0.550% |
| A3 | +0.056% | +0.641% | +0.155% | -0.100% | -0.591% | +0.227% |
| A4 | +0.914% | +0.526% | +0.086% | +0.828% | +0.101% | -0.264% |
The window beats the pro-rata full month for A1, A2 and A4, but only A4's overlap excess has LB95 above 0. For A3 the winners earned more over the full month than in the window.

## Verdict
- A1 (headline equal-weight long-short), A2 (loser short) and A3 (winner long, the only long-only actionable arm) FAIL the dev cost bar.
- A4 (value-weighted long-short, pre-registered as a sensitivity check) meets every dev cost-bar check.
  It is long-short, so it is not directly actionable if the paper books are long-only.
  It is one of four trials, and its 2016+ MDE (1.11%) is above its dev excess (0.91%).
  Dev windows are 132, under 150; positions are far above 150.
- Nothing goes to the paper books from a cost check. Whether A4 gets a pre-registered 2016+ test is Director's call.

## Files
- /workspace/imom-1224/RULES.md, RULES.sha256, RESULTS.md, STATUS.md
- mde.json, coverage_count.json, coverage_count.csv, results_dev.json, windows_A1..A4.csv
- screen.py, analyze.py, coverage.py, mde.py, mcap_coverage.py, permno_rematch.py, crsp_slice.py
- scratch/: ckpt/ (132 window checkpoints), permno_rematch.csv, crsp_2003_2015.parquet (box-only CRSP slice), paper.pdf
