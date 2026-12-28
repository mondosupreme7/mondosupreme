# SKIP note: Non-S&P 500 Pullback-in-Uptrend Short-Term Mean Reversion (5-day hold) (`sc-uptrend-pb-1228`)

Written Mon Dec 28, 2026 (ET). Dev window only (2016-01-01..2020-12-31). No bar dated 2021-01-01 or later was loaded or read. Simulated paper-trading research only; no live rule, swing gate or trading code changed.

## Verdict: SKIP at the dev pre-registration cost/excess screen

The study stopped before pre-registration. No `PREREG.md` was frozen, no extra variants were tuned, and the 2021+ test window remains locked and untouched.

## Pick & rule (locked before looking at any data)
- **Source:** Strategy Tester (own hypothesis, locked in daily picks before any dev read).
- **Universe:** Point-in-time non-S&P 500 US common stocks (`drop_sp500=True`) from the shared small-cap table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars including delisted names).
- **Eligibility:** Primary = prior close >= $5 and prior 20-day median dollar volume >= $5M (`eligible_5m`). Sensitivity (no-rescue) = >= $1M (`eligible_1m`).
- **Rule:** Long at close when the stock was in an established uptrend prior to the pullback (`a_close[t-3] > SMA100[t-3]` and 60-day return at `t-3` > 0), experiences an orderly 3-day pullback (`-15% <= ret_3d <= -5%`, with no single day `<= -12%`, excluding crash/big-drop reversals), and has tight prior spread (`prior_cs20_half <= 0.01`). Exit at close 5 trading days later.
- **Costs:** Frozen `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), never recalibrated. Primary order size $10k (1x) plus 2x stress line.
- **Controls:** Same-date random control (200 seeds, same entry/exit/hold), same-date equal-weight eligible universe, and SPY over each trade's exact timing.

## Dev cost/excess check (primary arm, 2016-2020)

| measure | value | bar | result |
|---|---:|---:|---|
| gross mean per trade | +0.321% | >= +0.400% | FAIL |
| gross excess vs SPY | +0.062% | >= +0.400% | FAIL |
| gross excess vs same-date random (200 seeds) | +0.171% | >= +0.400% | FAIL |
| mean round-trip cost ($10k 1x) | 1.349% | — | — |
| net $10k 1x mean per trade | -1.028% | > 0 | FAIL |
| net $10k 1x day-clustered LB95 | -1.472% | > 0 | FAIL |
| net $10k 1x non-overlapping 5d block LB95 | -1.032% | > 0 | FAIL |
| net $10k 2x stress mean | -2.377% | > 0 | FAIL |
| expectancy (r_equiv=3%) | -0.343R | >= +0.200R | FAIL |
| positive quarters (net $10k 1x) | 5/19 | > 50% | FAIL |

## Power & coverage
- **Trades / clusters:** 62101 trades across 1169 signal days and 235/251 non-overlapping 5-session calendar blocks (delisted exits: 44).
- **MDE IR:** 0.082 (signal-day clusters), 0.177 (non-overlapping 5d blocks) — well below the 0.80 underpowered threshold.
- **Data source & coverage:** Shared small-cap table (Alpaca SIP daily bars, SEC FTD universe, point-in-time non-S&P 500). Feature coverage is 100% on eligible bars. Per `ADDENDUM-coverage.md`, dev years 2016–2019 are tagged `FLAG` for delisted coverage under 90% (2016 84.1%, 2017 71.1%, 2018 84.7%, 2019 83.2%); 2020 is 91.8% ok.

## Why stopped
Gross mean (+0.321%) misses the +0.400% floor, and although there is a statistically consistent +0.171% gross bounce over the same-date random control (100th percentile of 200 seeds), it is below the +0.400% excess bar and roughly 8x smaller than the 1.349% frozen $10k round-trip cost, leaving net -1.028% (5/19 quarters positive). Sensitivity $1M is worse (-1.163% net, +0.093% vs random).

## Decision
**SKIP.** Stop before pre-registration. Test window (2021+) untouched. Nothing goes to the paper books.
