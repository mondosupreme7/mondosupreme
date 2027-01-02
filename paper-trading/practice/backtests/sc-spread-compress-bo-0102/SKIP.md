# SKIP note: Non-S&P 500 Spread-Compression & Liquidity-Expansion Breakout (40-day hold) (`sc-spread-compress-bo-0102`)

Written Sat Jan 2, 2027 (ET). Dev window only (2016-01-01..2020-12-31). No bar dated 2021-01-01 or later was loaded or read. Simulated paper-trading research only; no live rule, swing gate or trading code changed.

## Verdict: SKIP at the dev pre-registration gate screen

The study stopped before pre-registration. No `PREREG.md` was frozen, no extra variants were tuned, and the 2021+ test window remains locked and untouched.

## Pick & rule (locked before looking at any data)
- **Source:** Strategy Tester (microstructure liquidity-migration premium; Amihud & Mendelson 1986; Chordia, Subrahmanyam & Anshuman 2001; locked in PICKS.md before any dev read).
- **Data source:** Alpaca SIP daily bars via `/workspace/smallcap-universe/table/` (delisted included, `drop_sp500=True`, 100% table coverage).
- **Eligibility:** Primary = prior close `>= $5` and prior 20-day median dollar volume `>= $5M` (`eligible_5m`). `$1M` arm (`sens1m`) is reported as a no-rescue sensitivity check only.
- **Rule:** Eligible non-S&P 500 stock (`eligible_5m`); `prior_cs20_half[t] <= 0.70 * prior_cs20_half[t-60]` (`> 0`); `prior_adv20[t] >= 1.5 * prior_adv20[t-40]`; `prior_sigma20[t] <= daily cross-sectional median(prior_sigma20)`; fresh 60-day closing high (`a_close[t] >= max(a_close[t-60..t-1])`); 28-calendar-day cooldown per episode. Entry at close; hold 40 trading days, long-only.
- **Costs:** Frozen `smallcap-costmodel-1226` (PR #462), never recalibrated. Primary $10k (1x) plus 2x stress, plus 0.10%/side reference.

## Dev gate check (primary arm, 2016–2020)

| measure | value | bar | result |
|---|---:|---:|---|
| trades | 1,362 (639 signal days, 31 blocks) | >= 150 | PASS |
| MDE IR (31 non-overlapping 40d blocks) | 0.503 | <= 0.80 | PASS |
| gross mean per trade | +1.049% (median +0.524%) | >= +0.400% | PASS |
| mean RT cost ($10k 1x) | 0.785% | frozen | — |
| net $10k 1x mean per trade | +0.264% (median +0.143%) | > 0% | PASS |
| net $10k 2x stress | -0.521% | > 0% | **FAIL** |
| net at 0.10%/side reference | +0.849% | > 0% | PASS |
| gross excess vs same-date random (200 seeds) | -0.808% (random +1.857%, 1.0th pct) | >= +0.500% | **FAIL** |
| net excess vs same-date random ($10k 1x) | -1.593% | >= +0.400% | **FAIL** |
| median excess vs EW universe (P4) | -1.051% | > 0% | **FAIL** |
| 10%-trimmed excess vs EW universe (P4) | -0.823% | > 0% | **FAIL** |
| ex-2020 net mean / net excess vs EW (P4) | +0.432% / -1.146% (n=1099) | both > 0% | **FAIL** |
| day-clustered LB95 (net $10k 1x) | -0.563% | > 0% | **FAIL** |
| non-overlapping 40d block LB95 net excess (P2) | -2.925% (mean -1.869%) | > 0% | **FAIL** |
| calendar-time NW LB95 daily net excess (P2) | -0.1049% (t = -4.653, 1173 active days) | > 0% | **FAIL** |
| positive quarters (net $10k 1x) | 12/19 | > 50% | PASS |

### Report-only diagnostics (P1 & P3)
- **DSR (P1, report-only):** annualized calendar-time net excess SR = -9.065; DSR at cumulative raw N=468 = 0.0000, N_eff=234 = 0.0000, per-family N=30 = 0.0000.
- **CSCV PBO (P3, report-only):** N/A (single primary variant; stopped at dev gate before building a multi-variant pre-registration grid).

### By-year breakdown (primary arm, dev 2016–2020)

| year | trades | mean gross | mean net ($10k 1x) |
|---|---:|---:|---:|
| 2016 | 290 | +2.132% | +1.494% |
| 2017 | 287 | +1.619% | +1.011% |
| 2018 | 219 | -0.678% | -1.354% |
| 2019 | 303 | +0.827% | +0.161% |
| 2020 | 263 | +0.929% | -0.438% |

### Sensitivity arm (`$1M` ADV, no-rescue only)
- Trades: 1,869, gross mean +1.108%, net $10k 1x +0.314%, gross excess vs same-date random -0.379%.

Outcome: SKIP DEV_EXCESS, COST, EX2020, INSTABILITY — dev gross excess vs random = -0.808%; net excess = -1.593%; median excess = -1.051%; ex-2020 net excess = -1.146%
