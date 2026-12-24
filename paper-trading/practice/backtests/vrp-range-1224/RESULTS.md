# RESULTS: VRP_range SPY/BIL timing, dev screen 1990-2015
Simulated research only. Dev window only; no 2016+ price or return was loaded or computed.
RULES.md sha256 c6e34e13d23c916b91bc30fab850ac12de7cd3fb9b6b453f5c51375499462f14 (frozen before any strategy return).

## Verdict: FAIL (primary arm A1)
A1 = VRP_range, expanding median, overlapping 3-month tranches.
- Excess over the equal-exposure mix: +0.305% per trade at 0.05%/side. This is below the 0.40% bar.
- Month-clustered LB95 (Newey-West, 3 lags): -0.243%. This is not above 0.
- At 0.10%/side: +0.279%, which is positive.
- 5-year subperiods positive: 3 of 5.
The signal points the right way. The next-3-month SPY-minus-cash return averages +2.50% after a "hold SPY" signal and +1.15% after a "hold cash" signal.
But the edge over a same-exposure mix is too small and too noisy.

## Gates before results
- MDE, annualized IR = 2.8/sqrt(years):
  - Dev 1990-2015 (26.0 years, 104 non-overlapping 3-month holds): 0.55. Not above 0.8, so the screen continued.
  - 2016-01..2026-11 test (10.92 years, 43 non-overlapping holds, about 44 effective overlapping holds): 0.85. Above 0.8, so a 2016+ test would be underpowered.
  - Jul 2025-Nov 2026 alone: 2.35.
- Duplicate check (month-end signals):
  - vs VIX/VIX3M term structure, 2006-07..2015-12, n=114: Pearson -0.14, Spearman -0.31. Expanding-rank Pearson -0.26.
  - vs inverse-vol (1 / 63-day SPY realized vol): Pearson -0.40, Spearman -0.56. Expanding-rank Pearson -0.58.
  - No absolute correlation is above 0.7, so it is not a duplicate. The signs are negative: high VRP tends to come with higher, not lower, volatility.
  - For information only: vs inverse VIX level, Spearman -0.76.

## Arms (all at 0.05%/side unless noted; excess is per 3-month trade vs the equal-exposure mix)
| Arm | Rule | Avg SPY wt | Trades | Excess 0.05% | Excess 0.10% | LB95 | Subperiods >0 | CAGR | MaxDD | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| A1 primary | range, median, overlap | 0.50 | 274 | +0.305% | +0.279% | -0.243% | 3/5 | 6.73% | -48.7% | FAIL |
| A2 | range, median, non-overlap | 0.56 | 92 | +0.257% | +0.231% | -0.579% | 3/5 | 6.84% | -54.0% | FAIL |
| A3 | range, top tercile, overlap | 0.38 | 274 | +0.768% | +0.746% | +0.145% | 3/5 | 8.12% | -23.3% | clears bar* |
| A4 | range, top tercile, non-overlap | 0.43 | 92 | +0.805% | +0.782% | -0.182% | 4/5 | 8.50% | -37.9% | FAIL |
| A5 | close-to-close, median, overlap | 0.49 | 274 | +0.524% | +0.489% | +0.008% | 3/5 | 7.82% | -32.1% | clears bar* |
| A6 | close-to-close, top tercile, overlap | 0.34 | 274 | +0.832% | +0.804% | +0.294% | 3/5 | 8.16% | -20.4% | clears bar* |

*A3, A5 and A6 meet the four numeric dev checks. They cannot rescue A1, because the verdict is on the pre-declared primary arm and every arm is a trial.
They are also weaker than they look:
- Each trails SPY buy-and-hold CAGR (8.96%).
- Each is negative in 2013-2015: A3 -0.92%, A5 -0.47%, A6 -1.05% per trade.
- Much of their excess comes from 2008-2012: A3 +2.94% per trade.
- A5's LB95 is only +0.008%.
- A 2016+ test has MDE IR 0.85.
None is proposed for a test.

## Metrics, primary A1 (0.05%/side, 1992-12-31..2015-12-31)
- Total return +346.9%, CAGR 6.73%, max drawdown -48.7%.
- Equal-exposure mix (50.1% SPY): CAGR 6.06%, max drawdown -31.1%.
- SPY buy-and-hold: total return +618.9%, CAGR 8.96%, max drawdown -55.2%.
- Win rate 73.7%. Average win +4.14%, average loss -4.51%. Profit factor 2.58.
- Trades 274 (overlapping tranche holds). Average hold 63 trading days.
- Excess vs SPY per trade: -0.61%. Gross excess vs mix: +0.33%.
- Worst losing streak: 7 trades, decisions 2013-01-31..2013-07-31, compounded -0.33% (cash-leg holds).
- Worst peak-to-trough of A1 relative to its mix: -36.6% (2000-04-14 to 2009-03-09).

## Data notes
- Yahoo v8 daily bars: ^VIX, ^GSPC, SPY, BIL, ^IRX.
- Parkinson ranges use ^GSPC high/low, because SPY starts in 1993.
- Equity returns are SPY total return from 1993-01-30. Before that they are ^GSPC plus a 1.92%/yr dividend accrual.
- Cash is ^IRX before 2007-05-31 and BIL after.
- Trading starts 1992-12-31, after a 36-month threshold warm-up.

## Files
- /workspace/vrp-1224/RULES.md, RULES.sha256, RESULTS.md, STATUS.md
- mde.json, duplicate_check.json, results_dev.json, curves_dev.csv, trades_A1..A6.csv
- scratch/: yahoo_load.py, vrp_signal.py, mde.py, dup.py, dev_screen.py, signal_monthly_dev.csv
