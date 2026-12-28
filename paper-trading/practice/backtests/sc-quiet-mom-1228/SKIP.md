# SKIP note: Non-S&P 500 Low-Volatility Intermediate Momentum (40-day hold) (`sc-quiet-mom-1228`)

Written Mon Dec 28, 2026 (ET). Dev window only (2016-01-01..2020-12-31). No bar dated 2021-01-01 or later was loaded or read. Simulated paper-trading research only; no live rule, swing gate or trading code changed.

## Verdict: SKIP at the dev pre-registration cost/excess screen

The study stopped before pre-registration. No `PREREG.md` was frozen, no extra variants were tuned, and the 2021+ test window remains locked and untouched.

## Pick & rule (locked before looking at any data)
- **Source:** Strategy Tester (own hypothesis, locked in daily picks before any dev read).
- **Universe:** Point-in-time non-S&P 500 US common stocks (`drop_sp500=True`) from the shared small-cap table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars including delisted names).
- **Eligibility:** Primary = prior close >= $5 and prior 20-day median dollar volume >= $5M (`eligible_5m`). Sensitivity (no-rescue) = >= $1M (`eligible_1m`).
- **Rule:** Weekly rebalance (every 5th trading day on the SPY calendar). Long at close when 60-day skip-5 return (`a_close[t-5]/a_close[t-65] - 1`) is in the cross-sectional top quintile (>= 80th percentile) AND prior 20-day realized volatility (`prior_sigma20`) is in the cross-sectional bottom half (<= median) among eligible non-S&P 500 names on that date. Exit at close 40 trading days later.
- **Costs:** Frozen `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), never recalibrated. Primary order size $10k (1x) plus 2x stress line.
- **Controls:** Same-date random control (200 seeds, same entry/exit/hold), same-date equal-weight eligible universe, and SPY over each trade's exact timing.

## Dev cost/excess check (primary arm, 2016-2020)

| measure | value | bar | result |
|---|---:|---:|---|
| gross mean per trade | +3.062% | >= +0.400% | PASS |
| gross excess vs SPY | +0.208% | >= +0.400% | FAIL |
| gross excess vs same-date random (200 seeds) | -0.126% | >= +0.400% | FAIL |
| mean round-trip cost ($10k 1x) | 0.977% | — | — |
| net $10k 1x mean per trade | +2.086% | > 0 | PASS |
| net $10k 1x day-clustered LB95 | +0.918% | > 0 | PASS |
| net $10k 1x non-overlapping 40d block LB95 | -0.138% | > 0 | FAIL |
| net $10k 2x stress mean | +1.109% | > 0 | PASS |
| expectancy (r_equiv=5%) | 0.417R | >= +0.200R | PASS |
| positive quarters (net $10k 1x) | 14/19 | > 50% | PASS |

## Power & coverage
- **Trades / clusters:** 26673 trades across 236 signal days and 31/31 non-overlapping 40-session calendar blocks (delisted exits: 890).
- **MDE IR:** 0.182 (signal-day clusters), 0.503 (non-overlapping 40d blocks) — well below the 0.80 underpowered threshold.
- **Data source & coverage:** Shared small-cap table (Alpaca SIP daily bars, SEC FTD universe, point-in-time non-S&P 500). Feature coverage is 100% on eligible bars. Per `ADDENDUM-coverage.md`, dev years 2016–2019 are tagged `FLAG` for delisted coverage under 90% (2016 84.1%, 2017 71.1%, 2018 84.7%, 2019 83.2%); 2020 is 91.8% ok.

## Why stopped
Although absolute dev returns are positive (+3.062% gross, +2.086% net $10k 1x), the signal underperforms the same-date random control (-0.126% gross excess vs +0.400% bar) and fails the SPY excess bar (+0.208% vs +0.400%), with non-overlapping 40-day block LB95 of -0.138%. The apparent return is market/small-cap beta rather than stock-selection alpha. Sensitivity $1M confirms the same (-0.114% vs random).

## Decision
**SKIP.** Stop before pre-registration. Test window (2021+) untouched. Nothing goes to the paper books.
