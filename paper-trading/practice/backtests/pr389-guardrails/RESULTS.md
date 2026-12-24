# RESULTS — PR #389 Day-Trade Guardrails vs Pre-Merge Baseline (Paper Only, Simulated Money)

**Verdict: DEV FAIL — ALL 6 ARMS FAILED. Test window (2021–2026) NOT RUN per pre-registered kill condition.**
**Recommendation:** **Do not activate day-trade guardrails (keep day-trade entries paused); fix the prior-evening earnings-reaction gap in `earnings_in_hold_window` before any future earnings-filter study, and PR #391's swing/completed-bar fixes are verified in code.**

- **Pre-registration:** `PREREG.md` (locked before any results; `sha256: 12965a052f486e8ffc71c51aad5487feb5d52a60040848684fb52711f3894fa1`).
- **Commits:** Baseline `B0 = 1b6ec30` (main before #389); `V1 = 7debba0` (#389 merged); fix-forward PR #391 audited at `8a9cee4a775fea19a43c758ed7154181c92b9bbf`.
- **Dev window:** 2016-01-04 to 2020-12-31 (1,259 NYSE sessions, Alpaca SIP 1-minute & daily bars, 1,136 unique watchlist symbols; daily SIP starts 2016-01-04 so first eligible trades occur in March 2016 after warmup).
- **Costs:** 0.05%/side primary, stressed at 0.10%/side and 0.15%/side. Equity compounded from $1,000. Daily indicators use completed prior-day bars only.
- **Pass bar (PREREG):** `>= 150` trades, `expR >= +0.20R` at 0.05%/side, day-clustered 95% LB `> 0` (2,000 resamples, seed 389), `expR > 0` at 0.10%/side, positive in most calendar quarters, AND (for V1–V5) beats `B0` in `expR` at 0.05% and total return `>= B0`.
- **Kill condition triggered:** (1) No variant passed dev; (2) `B0_baseline` produced only 92 dev trades (`< 150`) before hitting the baseline `-10%` drawdown-from-peak halt on 2016-05-03. Per PREREG, the test window (2021–2026) and IEX test sensitivity check were not run.

---

## 1. Pre-Registered Pass-Bar Summary (Dev 2016–2020, SIP)

| Arm | Trades | Exp R (0.05%) | LB95 (0.05%) | Exp R (0.10%) | Exp R (0.15%) | Pos Quarters | Beats B0? | Verdict | Fail Reasons |
|---|---:|---:|---:|---:|---:|---:|:---:|:---:|---|
| **B0_baseline** (`1b6ec30`) | 92 | -0.1588R | -0.4379R | -0.1940R | -0.2440R | 1 / 2 | — | **FAIL** | trades<150, expR<0.2, LB95<=0, <=0 at 0.10%, quarters<=50% |
| **V1_full_bundle** (`7debba0`) | 1,408 | +0.0000R | -0.0607R | -0.0927R | -0.1656R | 12 / 20 | Yes | **FAIL** | expR<0.2, LB95<=0, <=0 at 0.10% |
| **V2_trend_agreement** | 510 | -0.0513R | -0.1482R | -0.3583R | -0.4186R | 2 / 6 | No (totRet) | **FAIL** | expR<0.2, LB95<=0, <=0 at 0.10%, quarters<=50%, totRet<B0 |
| **V3_sizing_caps** | 613 | -0.0418R | -0.1320R | -0.2163R | -0.2922R | 5 / 9 | No (totRet) | **FAIL** | expR<0.2, LB95<=0, <=0 at 0.10%, totRet<B0 |
| **V4_earnings_block** | 83 | -0.2058R | -0.4493R | -0.2669R | -0.3016R | 1 / 2 | No | **FAIL** | trades<150, expR<0.2, LB95<=0, <=0 at 0.10%, quarters<=50%, <B0 |
| **V5_minus2pct_halt** | 92 | -0.1588R | -0.4379R | -0.1940R | -0.2440R | 1 / 2 | No | **FAIL** | trades<150, expR<0.2, LB95<=0, <=0 at 0.10%, quarters<=50%, <=B0 |

- **Does the baseline itself pass?** **No.** `B0_baseline` fails every single criterion: 92 trades (underpowered), `-0.1588R` at 0.05%, `LB95 = -0.4379R`, `-0.1940R` at 0.10%, 1/2 positive quarters, and `-6.01%` total return.
- **Why trade counts differ across arms:** `B0`, `V4`, and `V5` hit the baseline permanent `-10%` drawdown-from-peak block early in 2016 (2016-05-03 for B0/V5; 2016-04-28 for V4; blocking ~12,423–12,451 subsequent signals). `V2` survived to 2017-05-11 (9,932 signals blocked after `-10%`), and `V3` to 2018-01-22 (8,380 signals blocked after `-10%`). Only `V1_full_bundle` traded the full 5-year dev window (2016-03-08 to 2020-12-31, 1,408 trades, `max_dd = -8.76%`) because its 25% notional cap (826 rejections), 1xATR gap shrink (88 rejections), trend filter (729 rejections), and earnings filter (623 rejections) reduced risk per trade enough to stay above the `-10%` halt — yet its per-trade expectancy was still essentially zero (`+0.00002R` at 0.05%, `-0.0927R` at 0.10%).
- **Why `V5_minus2pct_halt` equals `B0`:** With 0.5% risk per trade and max 2 open positions, intraday marked-to-market equity never breached `-2%` in a single session during the 92 trades before the `-10%` peak-drawdown halt.

---

## 2. Full Performance Metrics (0.05%/side, Dev 2016–2020, SIP)

SPY buy-and-hold over the same window (2016-01-04 open to 2020-12-31 close): **+103.63%**.

| Arm | Trades | Active Dates | End Equity ($) | Total Return | CAGR | Max DD | Win Rate | Avg Win ($) | Avg Loss ($) | Profit Factor | Avg Hold (min) | SPY B&H |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **B0_baseline** | 92 | 2016-03-02 to 2016-05-03 | $939.94 | -6.01% | -1.23% | -10.24% | 26.09% | $6.78 | -$3.28 | 0.731 | 111.4 | +103.63% |
| **V1_full_bundle** | 1,408 | 2016-03-08 to 2020-12-31 | $1,076.97 | +7.70% | +1.50% | -8.76% | 34.02% | $3.26 | -$1.60 | 1.052 | 136.2 | +103.63% |
| **V2_trend_agreement** | 510 | 2016-03-08 to 2017-05-11 | $934.46 | -6.55% | -1.35% | -10.41% | 34.71% | $5.62 | -$3.18 | 0.938 | 140.7 | +103.63% |
| **V3_sizing_caps** | 613 | 2016-03-02 to 2018-01-22 | $920.06 | -7.99% | -1.66% | -10.14% | 32.46% | $3.29 | -$1.78 | 0.891 | 154.7 | +103.63% |
| **V4_earnings_block** | 83 | 2016-03-02 to 2016-04-28 | $926.70 | -7.33% | -1.51% | -10.06% | 24.10% | $6.88 | -$3.35 | 0.652 | 107.3 | +103.63% |
| **V5_minus2pct_halt** | 92 | 2016-03-02 to 2016-05-03 | $939.94 | -6.01% | -1.23% | -10.24% | 26.09% | $6.78 | -$3.28 | 0.731 | 111.4 | +103.63% |

---

## 3. Risk Audits (0.05%/side, Dev 2016–2020)

| Arm | Gap-Through Stops | Extra Loss vs Stop ($) | EDGAR Earnings Coverage | Held Through Earnings Reaction | Worst Losing Streak | Streak Peak-to-Trough ($) | Streak Peak-to-Trough (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **B0_baseline** | 1 | $0.11 | 52 / 92 (56.5%) | 23 | 12 | -$53.54 | -5.18% |
| **V1_full_bundle** | 8 | $1.01 | 628 / 1,408 (44.6%) | **186** | 17 | -$28.48 (max streak -$29.48) | -2.88% |
| **V2_trend_agreement** | 4 | $2.20 | 302 / 510 (59.2%) | 164 | 14 | -$58.32 | -5.67% |
| **V3_sizing_caps** | 4 | $0.53 | 304 / 613 (49.6%) | 125 | 13 | -$25.43 (max streak -$30.32) | -2.66% |
| **V4_earnings_block** | 1 | $0.06 | 40 / 83 (48.2%) | **10** | 12 | -$53.26 | -5.23% |
| **V5_minus2pct_halt** | 1 | $0.11 | 52 / 92 (56.5%) | 23 | 12 | -$53.54 | -5.18% |

### Audit Finding — Why `held_through_earnings` is NOT 0 under V1 and V4
`scripts/paper_guardrails.py:585-591` (`earnings_in_hold_window`) checks only `session <= earnings_date <= session + 2 * hold_sessions`. When a company files its 8-K Item 2.02 **after the close on `session - 1`**, `session` is the earnings reaction day (and post-earnings gappers naturally qualify for the `>= 3%` gap watchlist), yet `earnings_date < session` so the forward-only window does **not** block it. As a result, `V1_full_bundle` still took **186** trades on earnings reaction sessions (out of 628 EDGAR-covered trades) despite blocking 623 same-day/upcoming earnings signals.

---

## 4. Partial-Bar Leak Diagnostic (Dev Baseline Signals)

Comparing `indicators_from_bars` with today's in-progress partial daily bar appended (as merged `7debba0` did in `intraday_step.py`) vs completed prior-day bars only:
- **Signals checked:** 92 (83 with comparable prior & partial indicators; 9 missing prior, 8 missing partial).
- **Trend-agreement decision flips:** **23 / 83 (27.7%)** (`prior_disagree = 10`, `partial_disagree = 17`).
- **ATR relative change:** median **5.87%**, 90th percentile **22.48%**.
- **Conclusion:** The partial-bar leak in `7debba0` materially altered over a quarter of trend-agreement decisions and shifted ATR sizing inputs.

---

## 5. Fix-Forward PR #391 Comparison & Code Audit (`8a9cee4a775fea19a43c758ed7154181c92b9bbf`)

- **Day-trade logic vs `7debba0`:** **Identical apart from the completed-bar fix.** The diff in `stocks/day-trade/engine/scripts/intraday_step.py` is 1 line (line 94: `daily[s] = G.completed_daily_bars(daily_bars or [], now)`), and `scripts/paper_guardrails.py` only adds `_bar_session_date` (lines 455–466), `session_close_reached` (lines 469–487), and `completed_daily_bars` (lines 490–511). Because this backtest already uses completed prior-day bars only, **`V1_full_bundle`'s dev FAIL directly covers PR #391's day-trade logic** (no extra arm required).
- **Code-reading verification at `8a9cee4a775fea19a43c758ed7154181c92b9bbf`:**
  1. **Swing guardrails enforced in `record_picks`, rejected picks not recorded — CONFIRMED.** `scripts/update-oversold-stocks.py:3211-3220` evaluates each eligible official pick via `verdict = consider_swing_paper_order(row, book, market, spy_bars=spy_bars, log=True, now=eastern_now())` (lines 3215–3217) and skips recording when `not verdict.get("_allowed")` (lines 3218–3220) before `document["picks"].append(...)` at line 3223. The old log-only dummy `evaluate_new_entry` call in `_log_swing_evaluations` was removed (line 3127).
  2. **SPY `ret21`/`ret63` use completed bars — CONFIRMED.** `scripts/update-oversold-stocks.py:3203-3204` (and `run_scan()` at line 3883) loads `spy_bars = load_spy_bars()` (defined at lines 3538–3544), and `consider_swing_paper_order` computes `spy_ind = guard.indicators_from_bars(guard.completed_daily_bars(spy_bars, clock))` at lines 3147–3150 with `None` fallback (explicitly not falling back to `market["ret21"]`/`market["ret63"]`). Individual stock guardrail indicators also use `completed_daily_bars` in `analyze()` (lines 1199–1212) and `_swing_indicators()` (lines 3043–3073).
  3. **Guard uses live paper-ledger equity, cash, and positions — CONFIRMED.** `scripts/update-oversold-stocks.py:3210` loads `book = load_json(ROOT / "stocks" / "paper" / "ledger.json") or {}`. `consider_swing_paper_order` reads `equity` from `book["balances"]["equity"]` (line 3136) and `cash` from `cashAvailable`/`cash` (lines 3137–3139), sizes shares via `settle.size_paper_order(equity, cash, entry, stop, rules=book.get("rules"))` (line 3142), and passes live `openPositions` + working `workingOrders` into `open_count=guard.open_slot_count(len(open_positions), len(working))` and `open_positions=open_positions` (lines 3151–3152, 3170, 3181). *(Minor note: `start_equity` and `current_equity` both receive `equity` at lines 3168–3169, so intraday marked drawdown within a single daily swing scan is not tracked.)*

---

## 6. `HOLDOUT.md` Caveat

Per `paper-trading/practice/backtests/HOLDOUT.md`, all data from 2024-01-01 onward (including Jul 2025–Nov 2026) is **spent** for day-trade variants (19 prior looks across Studies 1–4 and the SIP re-measurement). Even if any variant had passed dev (2016–2020) and test (2021–2026), approval for live paper rules would still require passing the **forward holdout** (`>= 150` forward trades and `>= 40` sessions after freeze). Because all 6 arms failed on untouched pre-2024 dev data (2016–2020), the study terminates here.
