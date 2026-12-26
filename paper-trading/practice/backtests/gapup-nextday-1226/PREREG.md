# Pre-registration: next-day continuation after unlabeled high-RVOL gap-ups (Saturday Dec 26, 2026 study)

Written Sat Dec 26, 2026 (ET), before any variant of this study was simulated. Simulated paper-trading research only; not advice. No trading code, live rule or swing gate is changed.

## 0. Pick and disclosure
- The ranked queue `paper-trading/practice/hypotheses.md` has two entries, both FAIL (VWAP-rejection breakeven, low-vol quintile). Stock Trader proposed no rule change this week. So this study picks a new theme: **gap behavior**, using the historical catalyst-events candidate list (`catalyst-events/events_all.csv`, 26,400 name-days, Jun 2024-Nov 2026).
- The catalyst event study (#242) tested only labeled catalyst days with intraday setups and noted that unlabeled gap days (about 74% of candidates) were excluded and not tested as a separate question.
- **Disclosed dev look before this prereg (cost check, dev only):** on dev, a descriptive screen of signed returns by label and direction was computed (no stops, no costs). It showed unlabeled gap-ups with a next-session open-to-close continuation of +0.725% per trade (n=3,881). Because several slices were viewed, this choice is dev-selected; any pass would be weak evidence and would need forward confirmation. The same screen showed the edge is concentrated: the equal-weighted daily mean was -0.131%, excess over SPY's same-session open-to-close was +0.011%, and 2025Q2 averaged +2.34% while the other four dev quarters were between -0.66% and +0.02%. No test-window (Jul 2025-Nov 2026) return was computed or viewed.

## 1. Hypothesis
Liquid stocks that gap up at least 3% on at least 2x relative volume without an earnings/FDA/guidance/executive-departure label keep rising during the next session, enough to clear costs.

## 2. Cost check (dev only, done before this prereg)
- Primary candidate: unlabeled gap-ups, long next-session open to next-session close. Gross +0.725% per trade >= 0.40%: **passes the gross bar**.
- Hold is one session, so the multi-day excess rule does not strictly apply; it is reported anyway: excess over SPY +0.011%, excess over the same-date random eligible-stock control +0.176% (control mean +0.549%). Both are below 0.40%. Recorded as a warning, not a skip, because the hold is intraday.

## 3. Data
- Events: catalyst-events candidate list (Alpaca SIP daily and 5-minute bars for gap and RVOL; labels from Robinhood earnings calendar and SEC EDGAR, point in time). Box copy of events_all.csv.
- Prices: Alpaca **SIP daily** bars, adjustment=all, cached on the box (`/workspace/dt-backtest/data/daily_sip*.pkl`, 2024-01-02..2026-12-09). Daily open/close design; no minute bars, so no IEX/SIP minute feed question. Robinhood minute bars are not used.
- Windows: dev 2024-06-03..2025-06-30; test 2025-07-01..2026-11-30, run once and only if dev passes. Trades belong to a window by event date.

## 4. Universe and mechanics
- Candidate name-day t: |gap| >= 3%, prior close >= $5, 3-month ADV >= $50M, SIP RVOL >= 2, no leveraged/inverse ETF or warrant/unit/right (as built in catalyst-events).
- Primary set: catalyst_type == `none` and direction == `up`.
- Entry: official SIP open of session t+1 (x (1+c)). Exit: official SIP close of session t+1 (x (1-c)), unless stopped.
- Stop: 4% below the raw entry open. If the session low <= stop, fill at the stop (the open cannot be through it). No target.
- Costs c = 0.05% per side, stressed 0.10% per side.
- 1R = 4% of the entry open (planned risk). R = net return / 0.04.
- One trade per qualifying name-day; no portfolio caps.

## 5. Variants (6, fixed)
- **V1 (primary): unlabeled gap-ups, next open to next close, 4% stop.** Only V1 can pass.
- V2: V1, only if the gap-day close > gap-day open (gap held).
- V3: V1, only if |gap| >= 5%.
- V4: V1, only when SPY's close on day t is above its 200-day SMA (regime filter).
- V5: V1 entered at the gap-day close instead, exit next close, stop 4% below the entry close (adds the overnight leg).
- V6: all gap-ups (labeled and unlabeled), next open to next close, 4% stop (sensitivity).
- No-rescue rule: V2-V6 cannot rescue V1. Every variant counts as a trial.

## 6. Controls
- SPY: SPY open-to-close on the same session t+1 (for V5, SPY close t to close t+1).
- Same-date random-stock control: for each trade, one random stock eligible on day t (prior close >= $5, 3-month ADV >= $50M, positive volume), same entry/exit timing, 1,000 draws, seed 20261226.
- "Beats the controls": mean net trade return exceeds the mean SPY same-window return and exceeds the random-control mean, both at 0.05%/side.

## 7. MDE
- Day-clustered SE of the dev V1 gross mean (computed on dev, dispersion only) = 0.621%. MDE (80% power, 5% two-sided) = 2.8 x SE = **1.74% per trade = 0.43R** (1R = 4%). The +0.20R bar (0.80%) is below the dev MDE, so a marginal pass cannot be confirmed statistically on dev; the economic bar still applies.
- MDE IR = 2.80 / sqrt(N_day_clusters) = 2.80 / sqrt(266) = **0.17** < 0.8: not underpowered by the IR rule.

## 8. Pass bar (V1, dev first; test only if dev passes)
All must hold:
1. at least 150 trades;
2. expectancy >= +0.20R at 0.05%/side;
3. day-clustered bootstrap 95% lower bound > 0 (10,000 resamples over sessions, seed 20261226);
4. expectancy > 0 at 0.10%/side;
5. positive in most quarters (dev: at least 3 of 5; test: at least 4 of 6), by event date, at 0.05%/side;
6. beats SPY and the same-date random control (section 6);
7. no-rescue rule.

## 9. Kill condition
- If V1 fails any pass-bar item on dev, the study is FAIL, the test window is not opened, and no rule is proposed.
- Paper forward-test kill (only relevant if V1 passes both windows): stop the forward test after 60 trades if cumulative net R at 0.10%/side is below -5R, or after 150 trades if mean net R at 0.10%/side is <= 0.
