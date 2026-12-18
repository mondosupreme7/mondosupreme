# Sector-momentum sleeve: independent rebuild (paper only)

Simulated money only. No orders, no account access, no swing-gate changes. Research record, not a recommendation.
Rebuild date: Fri 2026-12-18. Code written from scratch for this rebuild (Stock Trader's scripts were read only to learn their stated definitions, not reused).

## Verdict

| Variant (U11 universe, task spec) | 2014+ CAGR vs SPY-1pt (11.86%) | 2014+ MaxDD vs SPY (-23.9%) | Full MaxDD vs SPY (-50.8%) | DSR (N=15) | PBO (A,B,C,SPY) | Holds at 0.10%/side | Verdict |
|---|---|---|---|---|---|---|---|
| A ungated | 12.06% PASS | -16.4% PASS | -41.6% PASS | 0.762 FAIL | 0.676 FAIL | 11.75% < 11.86% FAIL | **FAIL** |
| B SPY > 200d gate | 6.47% FAIL | -17.1% PASS | -17.1% PASS | 0.873 FAIL | 0.676 FAIL | 6.13% FAIL | **FAIL** |
| C 2% band (hysteresis) | 9.60% FAIL | -17.1% PASS | -17.1% PASS | 0.911 FAIL | 0.676 FAIL | 9.30% FAIL | **FAIL** |

No variant passes. Nothing should go to shadow or paper trading on this evidence. A is the closest: it clears the return and drawdown tests at 0.05%/side, but misses the return test at 0.10%/side and fails DSR and PBO.

## Definitions

- **Universe (primary, as specified in the task):** QQQ, IWM, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY (11 ETFs, "U11").
  Stock Trader's code and write-up actually use 10 ETFs, **without XLB** ("U10" = QQQ, IWM, XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU). Both are reported. U10 is shown only to reconcile with their numbers.
- **Momentum:** 12-1 = adjusted close at month-end t-1 / adjusted close at month-end t-12 - 1. Rank at the month-end close t, hold the top 3 equal-weight from close t to the next month-end close. Weights drift within the month and are reset to equal weight at each month-end.
- **B gate:** invested if SPY adjusted close > its 200-trading-day SMA of adjusted closes at the month-end close; otherwise T-bills.
- **C gate, Stock Trader's definition (primary):** hysteresis. Exit to T-bills only when SPY < 0.98 x SMA200; re-enter only when SPY > 1.02 x SMA200; otherwise keep the prior state. Initial state = SPY > SMA200.
- **C alternate definition (the example in the brief):** exit when SPY < SMA200, re-enter only when SPY >= 1.02 x SMA200. This differs from Stock Trader's. It is reported as a sensitivity only and is not a candidate.
- **T-bill proxy:** ^IRX 13-week T-bill yield (Yahoo, history from 1991), prior close / 100 / 252 per trading day. BIL (starts 2007-05-30) was checked as an alternative: B full-sample CAGR changes by -0.01 pt.
- **Costs:** 0.05% per side on turnover = sum of absolute weight changes in the ETFs at each rebalance (a full switch to cash = 1.0 turnover). Stress at 0.10%. SPY buy-and-hold is gross.
- **MaxDD:** measured on month-end values, as in both prior studies. Daily-marked MaxDD is also shown.
- **Sharpe:** monthly excess return over T-bills, annualized (x sqrt(12)).
- **Sample:** monthly returns Jul 2001 to Dec 2026 (306 months; Dec 2026 is partial, through the 2026-12-17 close). Splits: 2001-07..2013-12 (150 months) and 2014-01..2026-12 (156 months).
- **First trade date:** the first decision is the 1999-12-31 close, and the first holding month is Jan 2000. At that point IWM (listed 2000-05-26) has no 12-month history, so it is ranked only once it has one. The reported sample starts Jul 2001, matching both prior studies.

## Data sources

| Series | Source used for results | Check |
|---|---|---|
| SPY, QQQ, IWM, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY, BIL | Yahoo Finance v8 daily **adjusted close** (pulled 2026-12-18; 2026-12-18 intraday bar dropped) | Identical to the Yahoo files Stock Trader used (max relative diff 0) |
| ^IRX | Yahoo Finance v8 | same |
| Robinhood read-only daily historicals (adjustment_type=all and =split), 1999-09 to 2026-12 | **Cross-check only, not used for results** | See below |

Robinhood daily bars exist back to 1999-09, earlier than the "mid-2023" note. But its dividend adjustment (adjustment_type=all) is broken in older history: it gives negative prices (for example XLB, XLK, XLU and XLY in 2002, and SPY in Mar 2009). The split-adjusted series has bad jumps (about -50% on 2002-04-25 for XLB, XLE, XLK, XLU and XLY; IWM in 2004-05). From 2023-06 on, Robinhood adjusted daily returns are close to Yahoo's for most symbols, but XLE, XLU and XLB differ noticeably. Over 2023-06..2026-12, total return differs by XLE +95.6% (RH) vs +69.1% (Yahoo), XLU +68.0% vs +47.3%, and XLB +47.4% vs +36.4%. Splicing Robinhood from 2023-06 onto Yahoo changes 20 monthly top-3 or gate decisions and lifts full-sample CAGR by about 0.2 pt (A 9.88% -> 10.10%). Because of this, Yahoo adjusted close is the result source for every series. Details: robinhood_overlap_check.json, rh_splice_check.json.

## 1. Results

CAGR / MaxDD (month-end) / Sharpe. Cost 0.05% per side unless marked.

### U11 (task universe, with XLB)
| Variant | Full 2001-07..2026-12 | 2001-2013 | 2014+ |
|---|---|---|---|
| A ungated | 9.88% / -41.6% / 0.57 | 7.67% / -41.6% / 0.44 | 12.06% / -16.4% / 0.71 |
| B gated | 8.86% / -17.1% / 0.66 | 11.40% / -14.7% / 0.94 | 6.47% / -17.1% / 0.43 |
| C 2% band (hysteresis) | 9.84% / -17.1% / 0.70 | 10.08% / -15.9% / 0.78 | 9.60% / -17.1% / 0.64 |
| C alternate band (sensitivity) | 9.97% / -14.2% / 0.77 | 11.74% / -14.2% / 0.97 | 8.29% / -10.4% / 0.60 |
| SPY buy & hold | 9.11% / -50.8% / 0.55 | 5.34% / -50.8% / 0.32 | 12.86% / -23.9% / 0.78 |

At 0.10% per side (U11): A 9.55 / -41.7 full, 11.75 / -16.5 in 2014+. B 8.54 / -17.3 full, 6.13 / -17.3 in 2014+. C 9.54 / -17.2 full, 9.30 / -17.2 in 2014+.

Daily-marked MaxDD, full / 2014+: A -46.8 / -31.5; B -22.4 / -22.4; C -22.4 / -22.4; SPY -55.2 / -33.7.

### U10 (Stock Trader's universe, no XLB), for reconciliation
| Variant | Full | 2001-2013 | 2014+ |
|---|---|---|---|
| A ungated | 9.17% / -43.9% / 0.54 | 6.07% / -43.9% / 0.36 | 12.23% / -16.4% / 0.72 |
| B gated | 8.86% / -17.1% / 0.67 | 11.23% / -15.2% / 0.95 | 6.63% / -17.1% / 0.44 |
| C 2% band | 9.70% / -17.1% / 0.70 | 9.63% / -15.9% / 0.76 | 9.78% / -17.1% / 0.65 |
| SPY | 9.11% / -50.8% | 5.34% / -50.8% | 12.86% / -23.9% |

Stock Trader reported U10 A 12.27%, B 6.65%, C 9.80%, SPY 12.90% for 2014+. The rebuild gets 12.23%, 6.63%, 9.78%, 12.86%. The monthly return series correlate at 1.0000 with theirs (mean absolute monthly difference 0.0002). The small CAGR gaps come from annualizing over 156/12 years here versus day counts there.

### Rolling 5-year windows (60 months, step 1 month, 247 windows ending 2006-06..2026-12), 0.05%/side
| Variant | Min CAGR | Median CAGR | Max CAGR | Windows beating SPY |
|---|---|---|---|---|
| A (U11) | -1.64% | 11.85% | 18.31% | 46.6% |
| B (U11) | 2.36% | 9.67% | 16.34% | 35.6% |
| C (U11) | 1.58% | 10.15% | 16.34% | 36.4% |
| A (U10) | -2.98% | 11.75% | 18.25% | 35.2% |
| B (U10) | 2.45% | 9.44% | 15.63% | 35.2% |
| C (U10) | 1.16% | 10.06% | 15.63% | 36.0% |

At 0.10%/side, U11 windows beating SPY: A 44.1%, B 35.2%, C 35.2%. No variant beats SPY in most 5-year windows.

## 2. Why B differs: Stock Trader 8.88% / -17.1% vs study 9.23% / -14.6%

All checks in this section are reproduced by gap_check.py.

The rebuild reproduces Stock Trader's B: 8.86% / -17.1% on Jul 2001..Dec 2026 (306 months), and **8.88% / -17.1%** on Aug 2001..Dec 2026 (305 months). The study's SPY figure (9.18%) and ungated figure (9.25%) match Aug 2001..Dec 2026 exactly in this rebuild (SPY 9.18%, A 9.25%), while Jul 2001..Dec 2026 gives SPY 9.11% and A 9.17%. So the study's window starts one month later. That accounts for the 8.86 vs 8.88 difference, but not for the gap to 9.23 / -14.6.

Each cause was changed on its own, U10 B, measured Aug 2001..Dec 2026 unless noted:

| Change (one at a time) | CAGR / MaxDD | Explains the gap? |
|---|---|---|
| Baseline, Aug 2001 start (adjusted SPY gate, close execution, ^IRX/252 cash, 0.05%/side) | 8.88% / -17.1% | reference |
| **Gate on unadjusted (price-only) SPY close vs SMA200 of unadjusted closes; returns still adjusted** | **9.15% / -14.7%** | **Mostly. MaxDD matches -14.6% within 0.1 pt; CAGR is 0.08 pt short of 9.23%** |
| Next-open execution | 8.36% / -21.2% (from Jul 2001) | No, worse |
| Gate read one day earlier | 8.72% / -16.8% (from Jul 2001) | No |
| Momentum 12-0 (no skip) | 9.27% / -19.3% (from Jul 2001) | No, drawdown worse |
| Momentum 11-1 / 13-1 / 6-1 | 10.12 / -16.9; 9.19 / -16.6; 8.79 / -17.3 (from Jul 2001) | No |
| Price-only returns for everything (no dividends) | 8.03% / -16.0% (from Jul 2001) | No |
| Mixed: adjusted SPY vs SMA of raw SPY, or the reverse | 2.42% / -8.8%; 7.51% / -43.9% (from Jul 2001) | No |
| Cash: BIL instead of ^IRX from 2007 | 8.85% / -17.1% (from Jul 2001) | No |
| Cash: zero yield | 8.49% / -17.6% (from Jul 2001) | No |
| Cash: ^IRX / 365 | 9.02% / -14.7% (raw gate) | No |
| Cost 0 / 0.025% per side | raw gate: 9.45% / -14.5%; 9.30% / -14.6% | No exact match |
| Drop partial Dec 2026 | 8.99% / -17.1% (from Jul 2001) | No |
| Add XLB (U11) | 8.88% / -17.1% | No |
| Raw-gate SMA length 150..250 | MaxDD -13.4% to -21.2%; CAGR 8.70-9.15% | No better match than 200 |

The raw-price gate flips 9 month-end decisions from invested to T-bills relative to the adjusted gate: 2002-03, 2004-07..09, 2005-04, 2009-05, 2011-12, 2018-11 and 2026-11. With it, B's worst month-end drawdown moves from 2018-09..2019-05 to 2011-04..2012-05. The study says it used adjusted close, but its code was not kept. The most likely explanation is that the study computed the SPY > 200d gate on unadjusted closes. About 0.08 pt of CAGR remains unexplained.

The adjusted-price gate is the consistent total-return definition, so the headline results use it. Under it, B's full-sample MaxDD is -17.1%, not -14.6%.

## 3. DSR and PBO

**Trial count.** Logged trials: study-2026-12-18 has 3 sector rows (ungated, gated, long-short) and 6 Donchian rows (2 rules x 3 regimes). The rigor study adds 5 sector variants (2% band month-end, 10-month SMA, absolute momentum, daily gate, daily 2% band) plus the SPY benchmark. That is **N = 15**. This rebuild re-runs A, B and C and adds no new candidate. Counting the C alternate-band sensitivity and the U11 versions as extra looks would raise N to about 18. DSR is shown for several N.

**Variance of trial Sharpes:** V = 0.00485 (monthly excess-return Sharpe, sample variance across the 9 sector/SPY series in Stock Trader's monthly file). The Donchian trials have no stored return series, so they are assumed to have the same variance.

DSR on monthly excess returns over T-bills, T = 306, full sample:

| Strategy | SR monthly (ann.) | skew / kurtosis | DSR N=3 | N=9 | **N=15** | N=18 |
|---|---|---|---|---|---|---|
| B (U11) | 0.191 (0.66) | -0.26 / 4.06 | 0.987 | 0.924 | **0.873** | 0.852 |
| C (U11) | 0.203 (0.70) | -0.16 / 4.38 | 0.992 | 0.950 | **0.911** | 0.894 |
| A (U11) | 0.166 (0.57) | -0.37 / 3.56 | 0.963 | 0.843 | **0.762** | 0.731 |
| B (U10) | 0.194 (0.67) | -0.29 / 4.06 | 0.988 | 0.931 | 0.883 | 0.862 |
| C (U10) | 0.202 (0.70) | -0.20 / 4.49 | 0.992 | 0.947 | 0.907 | 0.890 |

At 0.10%/side, N=15: B 0.845, C 0.892, A 0.732. On raw (not excess) returns, N=15: B 0.966, C 0.976, A 0.880. The raw basis is flattered because B and C sit in T-bills part of the time. The excess basis is the one used for the bar.

**PBO, CSCV across {A, B, C, SPY}, S = 16 (12,870 combinations), Sharpe criterion:**

| Set | Excess returns S=16 | Excess S=10 | Raw S=16 |
|---|---|---|---|
| U11, 0.05%/side | **0.676** | 0.667 | 0.613 |
| U11, 0.10%/side | 0.707 | 0.687 | 0.643 |
| U10, 0.05%/side | 0.662 | 0.635 | 0.582 |

The probability that the in-sample winner loses money out of sample is about 0.1%. The degradation slope is about -1.05. As Stock Trader noted, PBO here says the choice among close substitutes is unreliable, not that the family loses money.

## 4. Pass bar, judged on 2014+

- A: 2014+ CAGR 12.06% >= 11.86% PASS; 2014+ MaxDD -16.4% PASS; full MaxDD -41.6% PASS; DSR 0.762 FAIL; PBO 0.676 FAIL; at 0.10%/side 2014+ CAGR 11.75% FAIL. **A: FAIL.**
- B: 2014+ CAGR 6.47% FAIL; drawdowns PASS; DSR 0.873 FAIL; PBO FAIL; 0.10% FAIL. **B: FAIL.**
- C: 2014+ CAGR 9.60% FAIL; drawdowns PASS; DSR 0.911 FAIL; PBO FAIL; 0.10% FAIL. **C: FAIL.**

On U10 the verdicts are the same: A 2014+ 12.23% at 0.05% but 11.94% at 0.10%, with DSR 0.707; B and C trail SPY by more than 1 pt.

## Files
- sm_lib.py: data loading and the monthly simulator (own implementation).
- run_all.py: results table (results_table.csv), monthly returns (monthly_returns.csv), decisions_*.csv.
- rolling_dsr_pbo.py: rolling windows, DSR, PBO (rolling5y.json, dsr_pbo.json).
- gap_check.py (output gap_check.json): reproduces the B-mismatch checks in section 2, including the Aug 2001 start, the unadjusted-SPY gate (9.15% / -14.7%) and the ruled-out causes.
- rh_splice.py, robinhood_overlap_check.json, rh_splice_check.json: Robinhood cross-check.
- Raw Yahoo and Robinhood pulls stay on the box under /workspace/sector-momentum/data and are not committed. Rebuild them with the Yahoo v8 chart endpoint (adjusted close) and Robinhood daily historicals.

Decision: rejected by Director 2026-12-18; no shadow log.
