# Pre-Registration: Non-S&P 500 Catalyst Gap-and-Go Drift (`sc-gap-pead-1231`)

Frozen Thu Dec 31, 2026 (ET) BEFORE any read of the 2021-01-01..2026-11-30 test window.
Simulated paper-trading research only. No real brokerage accounts, no live rule changes, no swing-gate changes.

## Hypothesis & Mechanism
Post-earnings / catalyst announcement drift (Bernard & Thomas 1989; Chan 2003; Martineau 2022; Quant Decoded 2026) inferred directly from the price/volume table to guarantee 100% survivorship-safe feature coverage (avoiding the 84% ceiling of free SEC 8-K mapping). When a liquid non-S&P 500 stock gaps up sharply overnight (`>= +8%`), holds its gap through the regular session (`close >= open`, filtering out retail hype/offering fades), and prints an institutional dollar-volume shock (`>= 3.0x` prior 20-day median dollar volume), investors underreact to the fundamental shock and the stock drifts higher over the following 60 trading days.

## Data, Universe & Eligibility
- **Data source:** Shared small-cap daily table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars from 2016-01-04, SEC fails-to-deliver listed common-stock universe including delisted names), read via `smallcap_table.py` (`drop_sp500=True`) and `smallcap_harness.py`.
- **Universe:** Point-in-time non-S&P 500 US common stocks.
- **Eligibility:**
  - **Primary arm:** prior close `>= $5` and prior 20-day median dollar volume `>= $5M` (`eligible_5m`).
  - **Sensitivity arm (no-rescue):** prior close `>= $5` and prior 20-day median dollar volume `>= $1M` (`eligible_1m`). Cannot rescue a failed primary.
- **Coverage:** 100% feature coverage on eligible bars (all inputs computed strictly from trailing bars in the locked table). Delisted coverage lower bounds per `ADDENDUM-coverage.md` are tagged per year (dev 2016–2019 `FLAG`, 2020 `ok`; test years reported per table manifest).
- **Windows:**
  - Dev: `2016-01-01..2020-12-31` (screened and locked; dev MDE IR = 0.611 across 21 non-overlapping 60-day blocks, <= 0.80 bar).
  - Test: `2021-01-01..2026-11-30` (locked until this file is committed; unlocked ONCE; zero tuning on test).
  - Recent sub-window check: `2025-07-01..2026-11-30` reported separately and must be positive net.

## Costs & Controls
- **Cost model:** Frozen `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), never recalibrated.
- **Primary cost line:** $10,000 order size at 1x frozen cost, plus 2x frozen cost stress line (`net_10k_2x`) and flat 0.10%/side stress line.
- **Controls:** Same-date random control (200 seeds, same entry/exit/hold from the same eligible non-S&P 500 universe), same-date equal-weight eligible universe, and SPY over each trade's exact timing.

## Pre-Registered Variants (6 total: 1 primary + 5 symmetric ±1-step neighbours)
All variants are long-only, enter at the signal-day close, exclude extreme spikes (`|ret1| <= 0.60`), require `a_close >= a_open`, and exit at the close `hold_days` sessions later (delisted names exit at last available close; no stop).

| ID | Role | Gap threshold (`a_open/prev_close - 1`) | Volume shock (`dv / prior_adv20`) | Hold (sessions) |
|---|---|---:|---:|---:|
| **V1** | **PRIMARY** | `>= +8%` | `>= 3.0x` | **60** |
| V2 | Neighbour (gap -1 step) | `>= +6%` | `>= 3.0x` | 60 |
| V3 | Neighbour (gap +1 step) | `>= +10%` | `>= 3.0x` | 60 |
| V4 | Neighbour (hold -1 step) | `>= +8%` | `>= 3.0x` | 40 |
| V5 | Neighbour (vol -1 step) | `>= +8%` | `>= 2.0x` | 60 |
| V6 | Neighbour (vol +1 step) | `>= +8%` | `>= 4.0x` | 60 |

**No-rescue rule:** Only **V1 (PRIMARY)** on the `$5M` arm determines the study verdict. Neither V2–V6 nor the `$1M` sensitivity arm can rescue a failed V1 primary.

## Dev Summary (2016–2020, V1 Primary — screened prior to freeze)
- Trades: 1,647 across 749 signal days and 21 non-overlapping 60-day blocks (delisted exits: 64).
- Gross mean: +5.906%; mean RT cost ($10k 1x): 1.555%; net $10k 1x mean: +4.350% (+0.870R at r_equiv=5%); net $10k 2x stress: +2.795%.
- Day-clustered LB95 (net $10k 1x): +2.205%; non-overlapping 60d block LB95: +1.391% (MDE IR 0.611).
- Positive quarters: 15/20; all 5 dev years positive net $10k 1x.
- Same-date random control (200 seeds): gross excess +2.519% (100th pct), net excess after $10k 1x cost +0.964%; gross excess vs SPY +2.389%.

## Pass Bar on Untouched Test Window (2021-01-01..2026-11-30, V1 Primary)
All of the following must pass:
1. `>= 150` trades on the test window.
2. Net expectancy `>= +0.20R` (`net_10k_1x`, `r_equiv = 0.05`).
3. Day-clustered 95% lower bound (`net_10k_1x`) `> 0` AND non-overlapping 60-day block 95% lower bound `> 0`.
4. Positive at 2x frozen cost stress (`net_10k_2x > 0`) and positive at 0.10%/side stress cost.
5. Positive in most quarters (`> 50%` of test quarters, `net_10k_1x`).
6. Beats controls: gross excess vs same-date random `>= +0.40%`, net excess vs same-date random after $10k 1x cost `>= +0.40%`, and gross excess vs SPY `>= +0.40%`.
7. Positive on the `Jul 2025–Nov 2026` sub-window alone (`net_10k_1x > 0`).
8. `±1-step` neighbours (V2–V6) positive (`net_10k_1x > 0`).

## Report Metrics & Risk Audits
Report total return, CAGR (cohort curve), max drawdown, win rate, average win vs average loss, profit factor, trade count, average hold, buy-and-hold SPY over the same period, worst losing streak (peak-to-trough), non-overlapping 60-day block stats, per-year breakdown, and Jul 2025–Nov 2026 slice.

## Forward-Test Stop / Kill Condition
If V1 passes and is approved for simulated paper trading:
- Kill if after 30 closed paper trades (or 2 full quarters) realized net expectancy is `<= 0` or realized net return trails the same-date equal-weight non-S&P 500 control.
- Kill immediately if realized paper drawdown on the strategy sleeve exceeds 20% from peak equity.
