# SKIP note: Non-S&P 500 Post-Shock Washout Base & Volume Reclaim (40-day hold) (`sc-post-shock-reclaim-0102`)

Written Sat Jan 2, 2027 (ET). Dev window only (2016-01-01..2020-12-31). No bar dated 2021-01-01 or later was loaded or read. Simulated paper-trading research only; no live rule, swing gate or trading code changed.

## Verdict: SKIP at the dev pre-registration gate screen

The study stopped before pre-registration. No `PREREG.md` was frozen, no extra variants were tuned, and the 2021+ test window remains locked and untouched.

## Pick & rule (locked before looking at any data)
- **Source:** Strategy Tester (event-driven delayed institutional re-accumulation after forced-selling exhaustion; locked in PICKS.md before any dev read).
- **Data source:** Alpaca SIP daily bars via `/workspace/smallcap-universe/table/` (delisted included, `drop_sp500=True`, 100% table coverage).
- **Eligibility:** Primary = prior close `>= $5` and prior 20-day median dollar volume `>= $5M` (`eligible_5m`). `$1M` arm (`sens1m`) is reported as a no-rescue sensitivity check only.
- **Rule:** Eligible non-S&P 500 stock (`eligible_5m`: prior close >= $5, prior 20-day median dollar volume >= $5M); had a shock drop in `[t-30, t-10]` (`ret1 <= -12%` or `ret5 <= -15%`); no new low in `[t-9, t]` (`min_low_0_9 > min_low_10_30`); closes at a fresh 10-day closing high (`a_close[t] > max(a_close[t-10..t-1])`); `dollar_volume[t] >= 1.5 * prior_adv20[t]`; still >= 10% below 60-day high (`a_close[t] <= 0.90 * max_close_60`); 28-calendar-day cooldown per episode. Entry at close; hold 40 trading days, long-only.
- **Costs:** Frozen `smallcap-costmodel-1226` (PR #462), never recalibrated. Primary $10k (1x) plus 2x stress, plus 0.10%/side reference.

## Dev gate check (primary arm, 2016–2020)

| measure | value | bar | result |
|---|---:|---:|---|
| trades | 2,440 (681 signal days, 30 blocks) | >= 150 | PASS |
| MDE IR (30 non-overlapping 40d blocks) | 0.511 | <= 0.80 | PASS |
| gross mean per trade | +9.619% (median +5.823%) | >= +0.400% | PASS |
| mean RT cost ($10k 1x) | 2.000% | frozen | — |
| net $10k 1x mean per trade | +7.619% (median +3.953%) | > 0% | PASS |
| net $10k 2x stress | +5.619% | > 0% | PASS |
| net at 0.10%/side reference | +9.419% | > 0% | PASS |
| gross excess vs same-date random (200 seeds) | +2.733% (random +6.886%, 100.0th pct) | >= +0.500% | PASS |
| net excess vs same-date random ($10k 1x) | +0.733% | >= +0.400% | PASS |
| median excess vs EW universe (P4) | -0.147% | > 0% | **FAIL** |
| 10%-trimmed excess vs EW universe (P4) | +0.858% | > 0% | PASS |
| ex-2020 net mean / net excess vs EW (P4) | +2.198% / +0.183% (n=1272) | both > 0% | PASS |
| day-clustered LB95 (net $10k 1x) | +4.863% | > 0% | PASS |
| non-overlapping 40d block LB95 net excess (P2) | -1.605% (mean +0.016%) | > 0% | **FAIL** |
| calendar-time NW LB95 daily net excess (P2) | -0.1001% (t = -3.060, 1219 active days) | > 0% | **FAIL** |
| positive quarters (net $10k 1x) | 16/20 | > 50% | PASS |

### Report-only diagnostics (P1 & P3)
- **DSR (P1, report-only):** annualized calendar-time net excess SR = -6.450; DSR at cumulative raw N=468 = 0.0000, N_eff=234 = 0.0000, per-family N=30 = 0.0000.
- **CSCV PBO (P3, report-only):** N/A (single primary variant; stopped at dev gate before building a multi-variant pre-registration grid).

### By-year breakdown (primary arm, dev 2016–2020)

| year | trades | mean gross | mean net ($10k 1x) |
|---|---:|---:|---:|
| 2016 | 299 | +5.416% | +3.705% |
| 2017 | 246 | +2.305% | +0.765% |
| 2018 | 283 | +3.164% | +1.463% |
| 2019 | 444 | +4.163% | +2.444% |
| 2020 | 1168 | +15.874% | +13.523% |

### Sensitivity arm (`$1M` ADV, no-rescue only)
- Trades: 3,820, gross mean +7.438%, net $10k 1x +5.305%, gross excess vs same-date random +1.611%.

Outcome: SKIP DEV_EXCESS, INSTABILITY — dev median excess vs EW = -0.147%; non-overlapping 40d block LB95 = -1.605%; calendar-time NW t = -3.060 (daily LB95 = -0.1001%)
