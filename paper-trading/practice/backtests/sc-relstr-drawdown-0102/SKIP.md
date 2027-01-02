# SKIP note: Non-S&P 500 Market-Stress Relative-Strength Survivors (30-day hold) (`sc-relstr-drawdown-0102`)

Written Sat Jan 2, 2027 (ET). Dev window only (2016-01-01..2020-12-31). No bar dated 2021-01-01 or later was loaded or read. Simulated paper-trading research only; no live rule, swing gate or trading code changed.

## Verdict: SKIP at the dev pre-registration gate screen

The study stopped before pre-registration. No `PREREG.md` was frozen, no extra variants were tuned, and the 2021+ test window remains locked and untouched.

## Pick & rule (locked before looking at any data)
- **Source:** Strategy Tester (event-driven institutional flight-to-quality / relative-strength defense during broad SPY pullbacks; locked in PICKS.md before any dev read).
- **Data source:** Alpaca SIP daily bars via `/workspace/smallcap-universe/table/` (delisted included, `drop_sp500=True`, 100% table coverage).
- **Eligibility:** Primary = prior close `>= $5` and prior 20-day median dollar volume `>= $5M` (`eligible_5m`). `$1M` arm (`sens1m`) is reported as a no-rescue sensitivity check only.
- **Rule:** Broad market stress event (`spy_ret10[t] <= -3.0%`); eligible non-S&P 500 stock (`eligible_5m`) with `ret10[t] >= +2.0%`; `prior_sigma20[t] <= daily cross-sectional p75(prior_sigma20)`; `a_close[t] >= a_open[t]`; 21-calendar-day cooldown per episode. Entry at close; hold 30 trading days, long-only.
- **Costs:** Frozen `smallcap-costmodel-1226` (PR #462), never recalibrated. Primary $10k (1x) plus 2x stress, plus 0.10%/side reference.

## Dev gate check (primary arm, 2016–2020)

| measure | value | bar | result |
|---|---:|---:|---|
| trades | 4,408 (109 signal days, 16 blocks) | >= 150 | PASS |
| MDE IR (16 non-overlapping 30d blocks) | 0.700 | <= 0.80 | PASS |
| gross mean per trade | +5.159% (median +3.499%) | >= +0.400% | PASS |
| mean RT cost ($10k 1x) | 1.328% | frozen | — |
| net $10k 1x mean per trade | +3.831% (median +2.512%) | > 0% | PASS |
| net $10k 2x stress | +2.503% | > 0% | PASS |
| net at 0.10%/side reference | +4.959% | > 0% | PASS |
| gross excess vs same-date random (200 seeds) | -0.515% (random +5.675%, 2.0th pct) | >= +0.500% | **FAIL** |
| net excess vs same-date random ($10k 1x) | -1.843% | >= +0.400% | **FAIL** |
| median excess vs EW universe (P4) | -1.160% | > 0% | **FAIL** |
| 10%-trimmed excess vs EW universe (P4) | -0.983% | > 0% | **FAIL** |
| ex-2020 net mean / net excess vs EW (P4) | +1.296% / -2.116% (n=2670) | both > 0% | **FAIL** |
| day-clustered LB95 (net $10k 1x) | +1.755% | > 0% | PASS |
| non-overlapping 30d block LB95 net excess (P2) | -3.283% (mean -2.133%) | > 0% | **FAIL** |
| calendar-time NW LB95 daily net excess (P2) | -0.0947% (t = -4.509, 613 active days) | > 0% | **FAIL** |
| positive quarters (net $10k 1x) | 12/13 | > 50% | PASS |

### Report-only diagnostics (P1 & P3)
- **DSR (P1, report-only):** annualized calendar-time net excess SR = -12.466; DSR at cumulative raw N=468 = 0.0000, N_eff=234 = 0.0000, per-family N=30 = 0.0000.
- **CSCV PBO (P3, report-only):** N/A (single primary variant; stopped at dev gate before building a multi-variant pre-registration grid).

### By-year breakdown (primary arm, dev 2016–2020)

| year | trades | mean gross | mean net ($10k 1x) |
|---|---:|---:|---:|
| 2016 | 320 | +8.835% | +7.800% |
| 2018 | 1536 | +0.507% | -0.647% |
| 2019 | 814 | +3.395% | +2.406% |
| 2020 | 1738 | +9.420% | +7.726% |

### Sensitivity arm (`$1M` ADV, no-rescue only)
- Trades: 6,044, gross mean +4.797%, net $10k 1x +3.414%, gross excess vs same-date random -0.716%.

Outcome: SKIP DEV_EXCESS, COST, EX2020, INSTABILITY — dev gross excess vs random = -0.515%; net excess = -1.843%; median excess = -1.160%; ex-2020 net excess = -2.116%
