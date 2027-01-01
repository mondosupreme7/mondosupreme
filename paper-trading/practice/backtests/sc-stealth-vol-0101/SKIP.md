# SKIP note: Non-S&P 500 Quiet Volume-Shock Accumulation Drift (40-day hold) (`sc-stealth-vol-0101`)

Written Fri Jan 1, 2027 (ET). Dev window only (2016-01-01..2020-12-31). No bar dated 2021-01-01 or later was loaded or read. Simulated paper-trading research only; no live rule, swing gate or trading code changed.

## Verdict: SKIP at the dev pre-registration quick-screen & cost/excess check

The study stopped before pre-registration. No `PREREG.md` was frozen, no extra variants were tuned, and the 2021+ test window remains locked and untouched.

## Pick & rule (locked before looking at any data)
- **Source:** Strategy Tester (event-driven stealth institutional accumulation / block-crossing angle; Gervais, Kaniel & Mingelgrin 2001, JF; locked in `PICKS.md` before any dev read).
- **Universe:** Point-in-time non-S&P 500 US common stocks (`drop_sp500=True`) from the shared small-cap table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars including delisted names).
- **Eligibility:** Primary = prior close `>= $5` and prior 20-day median dollar volume `>= $5M` (`eligible_5m`).
- **Rule:** Long at signal-day close when `dollar_volume[t] >= 4.0 * prior_adv20[t]`, `|ret1[t]| <= 0.02`, `a_close[t] >= a_open[t]`, and `|ret5[t]| <= 0.15`. Exit at close 40 trading days later.
- **Costs:** Frozen `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), never recalibrated. Primary $10k (1x) plus 2x stress.

## Dev cost/excess check (primary arm, 2016–2020)

| measure | value | bar | result |
|---|---:|---:|---|
| trades | 4,848 (1,000 signal days, 31 blocks) | >= 150 | PASS |
| MDE IR (31 non-overlapping 40d blocks) | 0.503 | <= 0.80 | PASS |
| gross mean per trade | +0.454% (median +0.164%) | >= +0.400% | PASS |
| gross excess vs same-date random (200 seeds) | -0.651% (random +1.105%, 0th pct) | >= +0.500% | **FAIL** |
| mean RT cost ($10k 1x) | 0.928% | frozen | — |
| net $10k 1x mean per trade | -0.475% (median -0.262%) | > 0% | **FAIL** |
| net excess vs same-date random ($10k 1x) | -1.580% | >= +0.400% | **FAIL** |
| net $10k 2x stress | -1.403% | > 0% | **FAIL** |
| day-clustered LB95 (net $10k 1x) | -1.255% | > 0% | **FAIL** |
| positive quarters (net $10k 1x) | 11/20 (55.0%) | > 50% | PASS |
| gross excess vs SPY | -1.242% (SPY +1.696%) | >= +0.400% | **FAIL** |

- **By year (dev, net $10k 1x):** 2016 FLAG +1.548% (n=789), 2017 FLAG -0.303% (n=1,303), 2018 FLAG -1.753% (n=1,057), 2019 FLAG -0.124% (n=1,232), 2020 ok -2.403% (n=467).
- **Conclusion:** Quiet 4x volume shocks underperformed the same-date random control by -0.651% gross and lost -0.475% per trade net of frozen costs. Stopped at dev screen; test window untouched.
