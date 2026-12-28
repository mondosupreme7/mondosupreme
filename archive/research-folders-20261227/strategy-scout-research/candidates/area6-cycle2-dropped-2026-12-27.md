# Area 6 Cycle 2 — Intraday Microstructure, small-cap angle (2026-12-27 17:53 ET)

**Passed: 0.** Nobody messaged.

## Screened (measured on frozen PIT universe, /workspace/smallcap-universe/, panel from screens/event1227/panel_lean.parquet)
Script: screens/area6c2_bigdecline.py; full table: screens/area6c2_bigdecline_overnight.csv.
Universe: non-S&P 500 common stocks, prior close >= $5, prior 20d median DV >= $5M (primary) and >= $1M (sensitivity). Control: same-date equal-weight eligible universe, same holding window (|ret1|<=60% prints excluded). Costs: frozen smallcap-costmodel-1226 (PR #462), $10k order, round trip = 2 x cost/side at signal date. Dev 2016–2020, test 2021–2026 (2016–2019 delisted coverage <90% flag per ADDENDUM-coverage.md).

### 1. Large-decline overnight reversal (NEW) — Fehle & Zdorovtsov (2003), "Large price declines, news, liquidity and trading strategies: an intraday analysis"; practitioner summary via QuantifiedStrategies (https://substack.com/@quantifiedstrategies/note/c-153951631, claims ~1.73% overnight); StrategyQuant 20% drop setup (https://strategyquant.com/blog/backtesting-an-overnight-recovery-trading-strategy-20-drop-setup/).
Mechanism: liquidity-driven overshoot on big down days reverts overnight. Buy close t, exit next open (also 1/3/5-day closes).
Best arm: close-to-close <= -15%, exit next open, $5M: dev n=4,648 (878 dates), mean +0.724%, top-1%-trimmed +0.414%, median +0.246%, day-clustered t 3.8, MDE IR 0.094. Cost-model round trip 2.03% -> net -1.31%. Test (2021+) n=6,116: mean +0.385%, trim +0.061%, median +0.124%, net -2.40%. Count 2016+: 10,775.
Other arms (<= -8%, <= -10%, bottom 1% daily, intraday open-to-close <= -8%/-10%): trimmed means mostly negative or < +0.10% for overnight exits; 1–5d holds have negative medians and negative test means. $1M sensitivity no better.
Verdict: DROP. Gross passes on dev for the -15% overnight arm only, but costs (~1% per side on these names) leave it deeply net negative and it decayed out of sample (trimmed mean +0.06% in 2021+). Event calendar: none needed (price-triggered). Long-only: yes.

### 2. Dark Side of the Day: Overnight Price Jumps — Bahcivan, Dam & Gonenc (SSRN 5648748, Nov 2025), https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5648748
Abstract page not readable this run; overnight-jump -> next-day reversal overlaps the already-dropped overnight reversal (Dangl & Salbrechter) and new tug-of-war (Bahcivan 2025) families, and the measured big-decline overnight reversal above (closest free proxy) fails on cost. DROP (no new evidence of >=0.40% net-of-model edge).

### 3. 11 AM hour effect in NYSE small caps — Finance Research Letters 2025 (S1544612325018926)
45–60 min horizons; per-trade edge far below the cost model's 0.10%/side floor x2. DROP.

### 4. Order-book imbalance / queue-position ideas (FMZ, arXiv 2612.36065)
Need paid L2/L3 data and market making, not stock/ETF signals tradeable with free data. DROP.
