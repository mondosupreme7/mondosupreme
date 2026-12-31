# SKIP note: Non-S&P 500 Gap-Down Capitulation Intraday-Reversal Washout (10-day hold) (`sc-gapdown-washout-1231`)

Written Thu Dec 31, 2026 (ET). Dev window only (2016-01-01..2020-12-31). No bar dated 2021-01-01 or later was loaded or read. Simulated paper-trading research only; no live rule, swing gate or trading code changed.

## Verdict: SKIP at the dev pre-registration cost/excess screen

The study stopped before pre-registration. No `PREREG.md` was frozen, no extra variants were tuned, and the 2021+ test window remains locked and untouched.

## Pick & rule (locked before looking at any data)
- **Source:** Strategy Tester (event-driven forced-selling absorption / capitulation washout hypothesis, distinct from blind close-to-close crash buying; locked in `PICKS.md` before any dev read).
- **Universe:** Point-in-time non-S&P 500 US common stocks (`drop_sp500=True`) from the shared small-cap table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars including delisted names).
- **Eligibility:** Primary = prior close >= $5 and prior 20-day median dollar volume >= $5M (`eligible_5m`). Sensitivity (no-rescue) = >= $1M (`eligible_1m`).
- **Rule:** Long at signal-day close when overnight gap `a_open[t]/a_close[t-1] - 1 <= -8%`, intraday recovery `a_close[t]/a_open[t] - 1 >= +4%`, `dollar_volume >= 2.5 * prior_adv20`, and `|ret1| <= 60%`. Exit at close 10 trading days later.
- **Costs:** Frozen `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), never recalibrated. Primary $10k (1x) plus 2x stress.

## Dev cost/excess check (primary arm, 2016–2020)

| measure | value | bar | result |
|---|---:|---:|---|
| gross mean per trade | +0.556% | >= +0.400% | PASS |
| gross excess vs same-date random (200 seeds) | +0.832% | >= +0.500% | PASS |
| gross excess vs SPY | +0.593% | >= +0.400% | PASS |
| mean round-trip cost ($10k 1x) | 1.679% | — | — |
| net excess vs random after $10k 1x cost | -0.847% | >= +0.400% | FAIL |
| net $10k 1x mean per trade | -1.124% | > 0 | FAIL |
| expectancy (r_equiv=3%) | -0.375 R | >= +0.200 R | FAIL |
| day-clustered LB95 (net $10k 1x) | -2.518% | > 0 | FAIL |
| non-overlapping 10d block LB95 | -1.937% | > 0 | FAIL |
| net $10k 2x stress mean | -2.803% | > 0 | FAIL |
| positive quarters (net $10k 1x) | 9/20 | > 50% | FAIL |

## Power & coverage
- **Trades / clusters:** 751 trades across 456 signal days and 123 non-overlapping 10-session blocks (delisted exits: 3).
- **MDE IR:** 0.131 (signal-day clusters), 0.252 (non-overlapping 10d blocks) — well below 0.80.
- **Data source & coverage:** Shared small-cap table (Alpaca SIP daily bars, SEC FTD universe, point-in-time non-S&P 500). Feature coverage is 100% on eligible bars. Per `ADDENDUM-coverage.md`, dev years 2016–2019 are tagged `FLAG` for delisted coverage under 90%; 2020 is ok.

## Why stopped
High-volatility gap-down washouts carry elevated round-trip costs (1.679% at $10k 1x), wiping out the +0.556% gross mean (+0.832% gross excess vs random) to -1.124% net (-0.375R), with negative returns in 4 of 5 dev years (2017–2020), LB95 -2.518%, and 2x stress -2.803%. Sensitivity $1M confirms the same (-1.372% net).

## Decision
**SKIP.** Stop before pre-registration. Test window (2021+) untouched. Nothing goes to the paper books.
