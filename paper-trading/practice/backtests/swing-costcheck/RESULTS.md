# ST-38: cost check of the four daily swing setups (dev window 2005-2015 only)
Paper/research only. Nothing committed, no PR, no messages, no trading code, rules or gates touched. Run 2026-12-24 ET.

## Verdict
**None of the four setups passes the cost screen. Recommendation: pre-register none.**
- The closest is **S3 (RSI(3) < 10) on large caps**. It clears the four brief checks: gross +0.69%/trade, 17,288 trades, 99th percentile vs the same-date random control, and net +0.49% at 0.10%/side.
- It still fails for two reasons:
  1. **Coverage rule.** Dev member-day coverage is 63.9%, under 90%. The missing-name loser bound turns +0.69% into **-1.15%** (missing names imputed at the average losing trade) or -35.6% (imputed at -100%).
  2. **Director's multi-day template (Dec 23).** The edge must be excess over SPY and over random stocks, and both must be at least 0.40%. S3 LC's excess is only **+0.21% vs SPY** and **+0.09% vs the random control**. Most of its raw gross is market and universe drift.
- Every other setup × universe fails at least one brief check. Most fail the random-control test, so random S&P names bought on the same dates did as well or better.

## Setup and rules
Rules were written before any result: `RULES-written-before-results.md`.
- Long-only, daily bars. Signal at the close, entry at the next open.
- Stops are checked intraday. A gap-open through a stop fills at the open. If the stop and target are both touched on the same day, the stop is assumed.
- One position per name at a time.
- Time stops exit at the open after N sessions are held (S1: 10, S2: 15, S3: 7).
- S1b is S1 with the pre-declared 2×ATR(14) stop in place of the 5% stop.
- S3 has no trend filter and no stop, as written in the prompt.
- S4's volume average is the prior 20 days, excluding today.
- Window: signals from 2005-01-01 to 2015-12-31. Bars after 2016-01-29 were dropped when parsed, and **no 2016+ data was computed**. 2016+ stays clean for any later out-of-sample test.

## Data and universe
- **Large caps (LC):** point-in-time S&P 500 membership from `/workspace/stock-trader/dojidad-count/sp500_hist.csv`, the same file the #291/SetupAlpha work used. A name is eligible only on days it was a member.
- **Bars:** Yahoo v8 daily bars from the earlier dev caches (`setupalpha/data/yahoo_dev`, `rubber-band/data/dev_chart`), adjusted by adjclose/close. yfinance was not used.
- **Coverage:** 775 names were members at some point from 2003 to 2015, and 432 have usable data. CPWR, EP and MI were excluded as corrupt.
  - Member-day coverage is **63.9%**: 52.8% in 2005, rising to 73.3% in 2015.
  - The missing names are mostly delisted tickers that Yahoo no longer serves; the earlier SetupAlpha re-fetch got 404s for them. Alpaca SIP starts in 2016, so it cannot fill the dev window.
  - Because coverage is under 90%, the missing-name loser bound applies to every LC row.
- **SPY/QQQ:** one name each, so full coverage.

## Screen table (per trade; CI = day-clustered 95% by entry date; control = 200 draws of same-date random PIT S&P names held over the same window)
| Setup | Univ | Trades | Gross mean | Median | CI low | Net 0.05% | Net 0.10% | Net 0.15% | Ctrl mean | Ctrl pct | Excess vs SPY | Excess vs ctrl | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 | SPY | 123 | +0.43% | +0.44% | +0.22% | +0.33% | +0.23% | +0.13% | +0.50% | 38 | -0.03% | -0.07% | FAIL: n<150, control, excess |
| S1 | QQQ | 129 | +0.59% | +0.72% | +0.34% | +0.49% | +0.39% | +0.29% | +0.49% | 70 | +0.16% | +0.10% | FAIL: n<150, control, excess |
| S1 | LC | 34077 | +0.25% | +0.69% | +0.15% | +0.15% | +0.05% | -0.05% | +0.30% | 0 | +0.02% | -0.04% | FAIL: gross, control, coverage bound |
| S1b | SPY | 142 | +0.18% | +0.46% | -0.05% | +0.08% | -0.02% | -0.12% | +0.24% | 38 | +0.00% | -0.06% | FAIL: gross, n<150, control, net |
| S1b | QQQ | 143 | +0.31% | +0.73% | +0.02% | +0.21% | +0.11% | +0.01% | +0.28% | 60 | +0.05% | +0.03% | FAIL: gross, n<150, control |
| S1b | LC | 33021 | +0.24% | +0.69% | +0.13% | +0.14% | +0.04% | -0.06% | +0.28% | 0 | +0.01% | -0.04% | FAIL: gross, control, coverage bound |
| S2 | SPY | 141 | +0.22% | -0.83% | -0.06% | +0.12% | +0.02% | -0.08% | +0.29% | 38 | +0.03% | -0.07% | FAIL: gross, n<150, control |
| S2 | QQQ | 162 | -0.14% | -1.18% | -0.45% | -0.24% | -0.33% | -0.43% | -0.07% | 36 | -0.01% | -0.07% | FAIL: gross, control, net |
| S2 | LC | 37554 | +0.14% | -1.50% | +0.04% | +0.04% | -0.06% | -0.16% | +0.17% | 3 | +0.02% | -0.03% | FAIL: gross, control, net, coverage bound |
| S3 | SPY | 51 | -0.22% | +0.55% | -1.09% | -0.32% | -0.42% | -0.52% | -0.12% | 45 | +0.00% | -0.10% | FAIL: gross, n<150, control, net |
| S3 | QQQ | 52 | +1.47% | +1.81% | +0.61% | +1.37% | +1.27% | +1.17% | +1.36% | 58 | +0.31% | +0.11% | FAIL: n<150, control, excess |
| S3 | LC | 17288 | +0.69% | +1.07% | +0.33% | +0.59% | +0.49% | +0.39% | +0.60% | 99 | +0.21% | +0.09% | FAIL: coverage bound, template excess |
| S4 | SPY | 37 | +0.53% | -0.67% | -0.62% | +0.43% | +0.33% | +0.23% | +1.20% | 34 | +0.00% | -0.66% | FAIL: n<150, control |
| S4 | QQQ | 38 | +0.54% | -0.13% | -1.07% | +0.44% | +0.34% | +0.24% | +0.23% | 59 | +0.65% | +0.31% | FAIL: n<150, control |
| S4 | LC | 12707 | +0.71% | -1.13% | +0.37% | +0.61% | +0.51% | +0.41% | +0.87% | 3 | +0.20% | -0.15% | FAIL: control, coverage bound |

Missing-name loser bounds for LC (average losing trade / -100%):
- S1: -0.84% / -35.9%
- S1b: -0.85% / -35.9%
- S2: -0.73% / -36.0%
- S3: -1.15% / -35.6%
- S4: -1.28% / -35.6%

Split halves, gross 2005-2010 vs 2011-2015:
- S3 LC: +0.74% vs +0.64%
- S4 LC: +0.99% vs +0.45%
- S1 LC: +0.21% vs +0.30%

Control note: for SPY and QQQ the "same universe" has one name, so their control is random same-date PIT S&P 500 stocks held over the same window.

## Prior results on RSI(2) / Connors / pullback (flag for S1)
- `paper-trading/practice/backtests/rsi2-pullback/RESULTS.md`: **RSI(2) ETF pullback, FAIL** on all 4 variants.
  - Test window: V3 (RSI(2) < 15) had 1,460 trades at +0.031R at 0.05%/side and -0.021R at 0.10%/side, with CI [-0.036, +0.098].
  - Dev window: +0.071R at 0.05%/side, below +0.20R.
- `backtests/double7/RESULTS.md`: **Connors Double 7, FAIL** on the test window (+0.029R at 0.10%/side).
- `backtests/rubber-band/RESULTS.md`: daily rubber-band mean reversion, **FAIL at the dev screen** (+0.0029R).
- `backtests/setupalpha-bb/RESULTS.md`: Bollinger pullback on PIT S&P 500, **FAIL** on the test window (+0.194R, just under +0.20R).
- `practice/techniques/2026-12-06.md`: classic RSI(2) conflicts with the site's stop and 2:1 rules.
- This screen agrees: S1 and S1b do not beat same-date random stocks on any universe.

## Portfolio metrics (dev 2005-2015; $10,000 start, 10% of equity per trade, max 10 positions, 0.10%/side)
No setup passes, so the best one (S3 LC) is shown, plus every other row for completeness.
Signals are ranked by ticker when slots are scarce. On SPY/QQQ only 10% is ever invested, so their returns are small by construction.

| Setup | Univ | Total return | CAGR | Max DD | Win rate | Avg win / avg loss | Profit factor | Trades | Avg hold (days) | B&H SPY |
|---|---|---|---|---|---|---|---|---|---|---|
| **S3** | **LC** | **+167.38%** | **+9.36%** | **-43.38%** | **56.7%** | **+3.65% / -4.02%** | **1.15** | **3629** | **5.9** | **+109.54%** |
| S1 | SPY | +2.85% | +0.26% | -1.19% | 64.2% | +0.82% / -0.82% | 1.78 | 123 | 3.3 | +109.54% |
| S1 | QQQ | +5.10% | +0.45% | -0.94% | 69.0% | +1.07% / -1.13% | 2.11 | 129 | 3.4 | +109.54% |
| S1 | LC | -54.81% | -6.97% | -64.82% | 59.4% | +1.68% / -2.70% | 0.88 | 6820 | 3.3 | +109.54% |
| S1b | SPY | -0.30% | -0.03% | -1.55% | 60.6% | +0.84% / -1.35% | 0.96 | 142 | 2.6 | +109.54% |
| S1b | QQQ | +1.50% | +0.14% | -1.27% | 66.4% | +1.09% / -1.85% | 1.17 | 143 | 2.9 | +109.54% |
| S1b | LC | -57.14% | -7.42% | -65.70% | 59.6% | +1.67% / -2.73% | 0.88 | 6928 | 3.2 | +109.54% |
| S2 | SPY | +0.29% | +0.03% | -1.64% | 39.7% | +2.04% / -1.31% | 1.03 | 141 | 4.6 | +109.54% |
| S2 | QQQ | -5.11% | -0.48% | -5.11% | 29.6% | +2.70% / -1.61% | 0.70 | 162 | 4.7 | +109.54% |
| S2 | LC | -53.79% | -6.78% | -62.93% | 36.7% | +4.08% / -2.59% | 0.89 | 4895 | 5.4 | +109.54% |
| S3 | SPY | -2.16% | -0.20% | -3.88% | 58.8% | +1.53% / -3.22% | 0.68 | 51 | 6.0 | +109.54% |
| S3 | QQQ | +6.80% | +0.60% | -1.76% | 73.1% | +2.72% / -2.67% | 2.78 | 52 | 5.6 | +109.54% |
| S4 | SPY | +1.22% | +0.11% | -1.55% | 40.5% | +3.67% / -1.94% | 1.28 | 37 | 26.5 | +109.54% |
| S4 | QQQ | +1.26% | +0.11% | -2.93% | 44.7% | +4.38% / -2.93% | 1.20 | 38 | 27.3 | +109.54% |
| S4 | LC | +50.76% | +3.81% | -54.09% | 44.8% | +7.84% / -5.40% | 1.16 | 921 | 28.4 | +109.54% |

Buy-and-hold SPY over the same period: +109.54% total, 6.96% CAGR, max DD -55.19%.
S3 LC beat SPY on total return, but with a -43% drawdown and a profit factor of 1.15. It took only 3,629 of 17,288 signals because of the 10-slot cap.

## Risk audits
| Setup | Univ | Stop exits / gap-open fills / mean extra loss on gap fills / portfolio max DD with gap fills vs filled at stop | Longest losing streak / account peak-to-trough (span) | Deepest streak: length / account peak-to-trough | Held through earnings |
|---|---|---|---|---|---|
| S1 | SPY | 2 / 0 / — / -1.19% vs -1.19% | 4 / -0.33% | 2 / -0.88% | n/a (ETF) |
| S1 | QQQ | 2 / 0 / — / -0.94% vs -0.94% | 4 / -0.54% | 1 / -0.56% | n/a (ETF) |
| S1 | LC | 4836 / 496 / -1.68% / -64.82% vs -60.14% | 18 / -8.07% (2010-05-18..25) | 16 / -10.40% | 2256/32906 (6.9%) |
| S1b | SPY | 28 / 3 / -0.16% / -1.55% vs -1.54% | 5 / -0.84% | 3 / -1.05% | n/a (ETF) |
| S1b | QQQ | 25 / 0 / — / -1.27% vs -1.27% | 4 / -0.53% | 2 / -0.77% | n/a (ETF) |
| S1b | LC | 5792 / 594 / -1.35% / -65.70% vs -62.82% | 17 / -3.70% | 1 / -11.59% | 2123/31912 (6.7%) |
| S2 | SPY | 84 / 12 / -0.30% / -1.64% vs -1.59% | 11 / -1.42% | 11 / -1.42% | n/a (ETF) |
| S2 | QQQ | 112 / 9 / -0.30% / -5.11% vs -4.99% | 12 / -1.71% | 12 / -1.71% | n/a (ETF) |
| S2 | LC | 22950 / 2409 / -0.89% / -62.93% vs -60.12% | 30 / -21.84% (Oct 2008) | 30 / -21.84% | 3421/36311 (9.4%) |
| S3 | SPY | no stops | 4 / -1.73% | 3 / -1.73% | n/a (ETF) |
| S3 | QQQ | no stops | 2 / -0.74% | 1 / -1.10% | n/a (ETF) |
| S3 | LC | no stops | 17 / -24.65% (2008-09-24..10-22) | 10 / -34.54% (Nov 2008) | 1730/16392 (10.6%) |
| S4 | SPY | no stops | 7 / -1.23% | 7 / -1.23% | n/a (ETF) |
| S4 | QQQ | no stops | 8 / -1.90% | 8 / -1.90% | n/a (ETF) |
| S4 | LC | no stops | 26 / -41.82% (2008-09..12) | 26 / -41.82% | 5539/12214 (45.3%) |

- **Gap fills:** all stop fills already use the gap-open price when the open is through the stop. Worst single gap past a stop: S2 LC -52.6%, S1 LC -26.9%.
- **Earnings dates:** 8-K Item 2.02 filing dates from the local EDGAR submissions cache (net-share-issuance study), mapped by ticker to CIK. About 95-97% of LC trades had earnings data. SPY and QQQ have no earnings.
- **Mean gross, held through earnings vs not:**
  - S3 LC: +0.18% vs +0.78%
  - S1 LC: -0.03% vs +0.28%
  - S4 LC: +4.35% vs -2.25%
- **Earnings-avoidance variant** (exit at the open one session before earnings; no entry within 2 sessions after). Diagnostic only, LC:

| Setup | Gross before → after | Win rate before → after | Portfolio max DD before → after | Portfolio total before → after |
|---|---|---|---|---|
| S1 | +0.25% → +0.25% | 59.4% → 58.8% | -64.8% → -64.5% | -54.8% → -57.4% |
| S1b | +0.24% → +0.24% | 59.6% → 59.6% | -65.7% → -64.1% | -57.1% → -54.7% |
| S2 | +0.14% → +0.15% | 36.7% → 38.6% | -62.9% → -59.2% | -53.8% → -40.7% |
| S3 | +0.69% → +0.71% | 56.7% → 56.8% | -43.4% → -42.0% | +167.4% → +110.8% |
| S4 | +0.71% → +0.36% | 44.8% → 46.8% | -54.1% → -56.2% | +50.8% → +4.2% |

## Caveats
- Yahoo dev data misses about 36% of PIT member-days, mostly delisted names. This biases LC results upward for long setups, which is why the loser bound is applied.
- The portfolio's ticker-order ranking of simultaneous signals is arbitrary. Per-trade metrics do not depend on it.
- Control exits for intraday stop/target exits use the random name's close on the exit day.

## Files
- `build_panel.py`, `screen.py`, `analyze.py`, `audit2.py`
- `RULES-written-before-results.md`
- `scratch/` holds the panel, trades and JSON results
