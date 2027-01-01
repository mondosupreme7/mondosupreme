# Pre-Registration: Non-S&P 500 SEC Fails-to-Deliver (FTD) Spike Forced-Buy-In Drift (`sc-ftd-squeeze-0101`)

Frozen Fri Jan 1, 2027 (ET) BEFORE any read of the 2021-01-01..2026-11-30 test window.
Simulated paper-trading research only. No real brokerage accounts, no live rule changes, no swing-gate changes.

## Hypothesis & Mechanism
Short-interest and Reg SHO Rule 204 forced-buy-in pressure (Evans, Geczy, Musto & Reed 2009, *Review of Financial Studies*; Stratmann & Welborn 2013). When a liquid non-S&P 500 common stock records a severe spike in SEC CNS Fails-to-Deliver (`>= 3` FTD settlement days in a half-month release, peak daily FTD dollar value `>= 0.50 * prior_adv20` and `>= $2.5M`), short sellers and market makers face close-out obligations and crowded-short squeeze risk. Entering long strictly on the conservative SEC public release date captures delayed short-covering drift over the following 40 trading days.

## Data, Universe & Eligibility
- **Data source:** Shared small-cap daily table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars from 2016-01-04, SEC fails-to-deliver listed common-stock universe including delisted names), read via `smallcap_table.py` (`drop_sp500=True`) and `smallcap_harness.py`, joined to raw SEC CNS FTD half-month text files (`/workspace/smallcap-universe/ftd/`).
- **Universe:** Point-in-time non-S&P 500 US common stocks.
- **Eligibility:**
  - **Primary arm:** prior close `>= $5` and prior 20-day median dollar volume `>= $5M` (`eligible_5m`).
  - **Sensitivity arm (no-rescue):** prior close `>= $5` and prior 20-day median dollar volume `>= $1M` (`eligible_1m`). Cannot rescue a failed primary.
- **Strict publication lag (zero lookahead):**
  - First-half month release (`a`, settlement days 1–15 of month `M`): SEC publishes at end of month `M`; actionable on the first trading session on or after day 1 of month `M+1`.
  - Second-half month release (`b`, settlement days 16–end of month `M`): SEC publishes mid month `M+1`; actionable on the first trading session on or after day 16 of month `M+1`.
- **Coverage:** 100% SEC CNS FTD coverage across the universe (all 120/120 dev half-months 2016–2020 and 142/142 test half-months 2021–Nov 2026 present; the universe itself is built from SEC FTD feeds, and missing rows mean zero/below-threshold fails). Delisted coverage lower bounds per `ADDENDUM-coverage.md` are tagged per year (dev 2016–2019 `FLAG`, 2020 `ok`; test years reported per table manifest).
- **Windows:**
  - Dev: `2016-01-01..2020-12-31` (screened and locked; dev MDE IR = 0.503 across 31 non-overlapping 40-day blocks, <= 0.80 bar).
  - Test: `2021-01-01..2026-11-30` (locked until this file is committed; unlocked ONCE; zero tuning on test).
  - Recent sub-window check: `2025-07-01..2026-11-30` reported separately and must be positive net.

## Costs & Controls
- **Cost model:** Frozen `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), never recalibrated.
- **Primary cost line:** $10,000 order size at 1x frozen cost (`net_10k_1x`), plus 2x frozen cost stress line (`net_10k_2x`) and flat 0.10%/side stress line.
- **Controls:** Same-date random control (200 seeds for primary, 100 for neighbours, same entry/exit/hold from the same eligible non-S&P 500 universe), same-date equal-weight eligible universe, and SPY over each trade's exact timing.

## Pre-Registered Variants (6 total: 1 primary + 5 symmetric ±1-step neighbours)
All variants are long-only, require peak daily FTD dollar value `>= $2.5M`, enter at the conservative publication-day close, and exit at the close `hold_days` sessions later (delisted names exit at last available close; no stop).

| ID | Role | Peak FTD $ / `prior_adv20` | Min FTD days in half-month | Hold (sessions) |
|---|---|---:|---:|---:|
| **V1** | **PRIMARY** | `>= 0.50` | `>= 3` | **40** |
| V2 | Neighbour (ratio -1 step) | `>= 0.35` | `>= 3` | 40 |
| V3 | Neighbour (ratio +1 step) | `>= 0.75` | `>= 3` | 40 |
| V4 | Neighbour (hold -1 step) | `>= 0.50` | `>= 3` | 20 |
| V5 | Neighbour (hold +1 step) | `>= 0.50` | `>= 3` | 60 |
| V6 | Neighbour (days -1 step) | `>= 0.50` | `>= 2` | 40 |

**No-rescue rule:** Only **V1 (PRIMARY)** on the `$5M` arm determines the study verdict. Neither V2–V6 nor the `$1M` sensitivity arm can rescue a failed V1 primary.

## Dev Summary (2016–2020, V1 Primary — screened prior to freeze)
- Trades: 1,427 across 115 publication dates and 31 non-overlapping 40-day blocks (delisted exits: 26).
- Gross mean: +4.577%; mean RT cost ($10k 1x): 1.365%; net $10k 1x mean: +3.213% (+0.643R at `r_equiv = 5%`); net $10k 2x stress: +1.848%; flat 0.10%/side stress: +4.377%.
- Day-clustered LB95 (net $10k 1x): +0.069%; non-overlapping 40-day block mean +3.636% (block LB95 -0.077%, MDE IR 0.503).
- Positive quarters: 14/20; all 5 dev years positive net $10k 1x (2016 +4.612%, 2017 +2.483%, 2018 +3.619%, 2019 +1.482%, 2020 +4.306%).
- Same-date random control (200 seeds): gross excess +2.547% (100th pct), net excess after $10k 1x cost +1.182%; gross excess vs SPY +2.613%.

## Pass Bar on Untouched Test Window (2021-01-01..2026-11-30, V1 Primary)
All of the following must pass:
1. `>= 150` trades on the test window.
2. Net expectancy `>= +0.20R` (`net_10k_1x`, `r_equiv = 0.05`).
3. Day-clustered 95% lower bound (`net_10k_1x`) `> 0` AND non-overlapping 40-day block 95% lower bound `> 0`.
4. Positive at 2x frozen cost stress (`net_10k_2x > 0`) and positive at 0.10%/side stress cost.
5. Positive in most quarters (`> 50%` of test quarters, `net_10k_1x`).
6. Beats controls: gross excess vs same-date random `>= +0.40%`, net excess vs same-date random after $10k 1x cost `>= +0.40%`, and gross excess vs SPY `>= +0.40%`.
7. Positive on the `Jul 2025–Nov 2026` sub-window alone (`net_10k_1x > 0`).
8. `±1-step` neighbours (V2–V6) positive (`net_10k_1x > 0`).

## Report Metrics & Risk Audits
Report total return, CAGR (cohort curve), max drawdown, win rate, average win vs average loss, profit factor, trade count, average hold, buy-and-hold SPY over the same period, worst losing streak (peak-to-trough), non-overlapping 40-day block stats, per-year breakdown, and Jul 2025–Nov 2026 slice.

## Forward-Test Stop / Kill Condition
If V1 passes and is approved for simulated paper trading:
- Kill if after 30 closed paper trades (or 2 full quarters) realized net expectancy is `<= 0` or realized net return trails the same-date equal-weight non-S&P 500 control.
- Kill immediately if realized paper drawdown on the strategy sleeve exceeds 20% from peak equity.
