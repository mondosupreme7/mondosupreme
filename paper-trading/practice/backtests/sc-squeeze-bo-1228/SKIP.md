# SKIP note: Non-S&P 500 Volatility-Squeeze 20-Day High Breakout (20-day hold) (`sc-squeeze-bo-1228`)

Written Mon Dec 28, 2026 (ET). Dev window only (2016-01-01..2020-12-31). No bar dated 2021-01-01 or later was loaded or read. Simulated paper-trading research only; no live rule, swing gate or trading code changed.

## Verdict: SKIP at the dev pre-registration cost/excess screen

The study stopped before pre-registration. No `PREREG.md` was frozen, no extra variants were tuned, and the 2021+ test window remains locked and untouched.

## Pick & rule (locked before looking at any data)
- **Source:** Strategy Tester (own hypothesis, locked in daily picks before any dev read).
- **Universe:** Point-in-time non-S&P 500 US common stocks (`drop_sp500=True`) from the shared small-cap table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars including delisted names).
- **Eligibility:** Primary = prior close >= $5 and prior 20-day median dollar volume >= $5M (`eligible_5m`). Sensitivity (no-rescue) = >= $1M (`eligible_1m`).
- **Rule:** Long at close when prior 20-day realized volatility is compressed relative to trailing 120-day volatility (`prior_sigma20 / prior_sigma120 <= 0.70`), closing price breaks to a new 20-day high (`a_close[t] > max(a_close[t-20..t-1])`), dollar volume confirms (`dollar_volume >= 1.5 * prior_adv20`), and `|ret1| <= 60%`. Exit at close 20 trading days later.
- **Costs:** Frozen `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), never recalibrated. Primary order size $10k (1x) plus 2x stress line.
- **Controls:** Same-date random control (200 seeds, same entry/exit/hold), same-date equal-weight eligible universe, and SPY over each trade's exact timing.

## Dev cost/excess check (primary arm, 2016-2020)

| measure | value | bar | result |
|---|---:|---:|---|
| gross mean per trade | +0.642% | >= +0.400% | PASS |
| gross excess vs SPY | -0.472% | >= +0.400% | FAIL |
| gross excess vs same-date random (200 seeds) | -0.058% | >= +0.400% | FAIL |
| mean round-trip cost ($10k 1x) | 1.127% | — | — |
| net $10k 1x mean per trade | -0.485% | > 0 | FAIL |
| net $10k 1x day-clustered LB95 | -0.910% | > 0 | FAIL |
| net $10k 1x non-overlapping 20d block LB95 | -1.889% | > 0 | FAIL |
| net $10k 2x stress mean | -1.612% | > 0 | FAIL |
| expectancy (r_equiv=4%) | -0.121R | >= +0.200R | FAIL |
| positive quarters (net $10k 1x) | 8/19 | > 50% | FAIL |

## Power & coverage
- **Trades / clusters:** 23824 trades across 1101 signal days and 59/62 non-overlapping 20-session calendar blocks (delisted exits: 332).
- **MDE IR:** 0.084 (signal-day clusters), 0.356 (non-overlapping 20d blocks) — well below the 0.80 underpowered threshold.
- **Data source & coverage:** Shared small-cap table (Alpaca SIP daily bars, SEC FTD universe, point-in-time non-S&P 500). Feature coverage is 100% on eligible bars. Per `ADDENDUM-coverage.md`, dev years 2016–2019 are tagged `FLAG` for delisted coverage under 90% (2016 84.1%, 2017 71.1%, 2018 84.7%, 2019 83.2%); 2020 is 91.8% ok.

## Why stopped
Gross mean (+0.642%) is wiped out by frozen $10k round-trip costs (1.127%), leaving net -0.485% (day LB95 -0.910%, block LB95 -1.889%, 8/19 quarters positive), and gross excess is negative against both the same-date random control (-0.058%) and SPY (-0.472%). Sensitivity $1M is worse (-0.856% net, -0.297% vs random).

## Decision
**SKIP.** Stop before pre-registration. Test window (2021+) untouched. Nothing goes to the paper books.
