# SKIP note: Non-S&P 500 52-Week High Catalyst Volume-Shock Drift (40-day hold) (`sc-52w-volshock-1231`)

Written Thu Dec 31, 2026 (ET). Dev window only (2016-01-01..2020-12-31). No bar dated 2021-01-01 or later was loaded or read. Simulated paper-trading research only; no live rule, swing gate or trading code changed.

## Verdict: SKIP at the dev pre-registration cost/excess screen

The study stopped before pre-registration. No `PREREG.md` was frozen, no extra variants were tuned, and the 2021+ test window remains locked and untouched.

## Pick & rule (locked before looking at any data)
- **Source:** Strategy Tester (event-driven 52-week high anchoring + institutional volume-surge breakout hypothesis, locked in `PICKS.md` before any dev read).
- **Universe:** Point-in-time non-S&P 500 US common stocks (`drop_sp500=True`) from the shared small-cap table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars including delisted names).
- **Eligibility:** Primary = prior close >= $5 and prior 20-day median dollar volume >= $5M (`eligible_5m`). Sensitivity (no-rescue) = >= $1M (`eligible_1m`).
- **Rule:** Long at signal-day close when `a_close[t] > max(a_close[t-252..t-1])` (>= 200 prior sessions), `ret1 >= +5%`, `|ret1| <= 60%`, close in upper 30% of session range (`(close - low) / (high - low) >= 0.70`), and `dollar_volume >= 3.0 * prior_adv20`. Exit at close 40 trading days later.
- **Costs:** Frozen `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), never recalibrated. Primary $10k (1x) plus 2x stress.

## Dev cost/excess check (primary arm, 2016–2020)

| measure | value | bar | result |
|---|---:|---:|---|
| gross mean per trade | +2.396% | >= +0.400% | PASS |
| gross excess vs same-date random (200 seeds) | +1.152% | >= +0.500% | PASS |
| gross excess vs SPY | +0.829% | >= +0.400% | PASS |
| mean round-trip cost ($10k 1x) | 1.483% | — | — |
| net excess vs random after $10k 1x cost | -0.331% | >= +0.400% | FAIL |
| net $10k 1x mean per trade | +0.913% | > 0 | PASS |
| expectancy (r_equiv=5%) | +0.183 R | >= +0.200 R | FAIL |
| day-clustered LB95 (net $10k 1x) | -0.306% | > 0 | FAIL |
| non-overlapping 40d block LB95 | -2.608% | > 0 | FAIL |
| net $10k 2x stress mean | -0.570% | > 0 | FAIL |
| positive quarters (net $10k 1x) | 12/17 | > 50% | PASS |

## Power & coverage
- **Trades / clusters:** 2,271 trades across 774 signal days and 27 non-overlapping 40-session blocks (delisted exits: 38).
- **MDE IR:** 0.101 (signal-day clusters), 0.539 (non-overlapping 40d blocks) — below 0.80.
- **Data source & coverage:** Shared small-cap table (Alpaca SIP daily bars, SEC FTD universe, point-in-time non-S&P 500). Feature coverage is 100% on eligible bars with >=200 sessions history. Per `ADDENDUM-coverage.md`, dev years 2016–2019 are tagged `FLAG` for delisted coverage under 90%; 2020 is ok.

## Why stopped
Although gross excess vs the same-date random control is +1.152%, the 1.483% round-trip cost consumes the entire excess (-0.331% net excess vs random), leaving expectancy at +0.183R (< +0.20R), day-clustered LB95 at -0.306%, non-overlapping 40d block LB95 at -2.608%, top-1%-trimmed net at -0.201%, and 2x stress at -0.570%.

## Decision
**SKIP.** Stop before pre-registration. Test window (2021+) untouched. Nothing goes to the paper books.
