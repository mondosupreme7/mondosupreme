# Pre-registration: ORB both-sides-break rule (Stock Trader proposal), day-trade paper book

Written Dec 18, 2026 (ET), **before any variant of this study was simulated**. No result of this study exists yet.
Paper only, informational, not advice. Simulated money only; no brokerage order, account or alert call. Swing gates and live rules unchanged.

## Proposal (Stock Trader)
In ORB, if the first bar after the opening range trades through BOTH the OR high and the OR low, skip ORB for that ticker that day
(the VWAP setup is still allowed). Alternative: take whichever side that bar closed on.

## Current engine behavior (baseline), from code
rules.md v1.3 says "Only the first break of the range counts" and does not define the both-sides case.
The live engine (stocks/day-trade/engine/scripts/intraday_step.py, lines 184-190) and the backtest port used here check the long
trigger first: `if b['h'] >= lt and fresh_l: long; elif b['l'] <= stt and fresh_s: short`. So when one 1-minute bar trades through both
triggers and both sides are still fresh, **the engine takes the LONG** (if the long passes its filters; if the long is blocked by a filter,
no short is taken on that bar either, and neither side is fresh afterwards, so ORB is over for that name that day).
Baseline V0 = this behavior. With the new switch off, obs_sim.py reproduces catalyst-events/cat_sim.py exactly
(checked on all candidate ticker-days Jun 3-28, 2024, SIP, 1,148 replays, 0 mismatches; a code check, no results scored).

## Definitions (fixed now)
- OR = 9:30-9:34 ET high/low. Long trigger lt = OR high + $0.01, short trigger st = OR low - $0.01 (engine values).
- "Trades through both" = the bar's high >= lt AND its low <= st.
- "First bar after the opening range" = the first 1-minute bar at or after 9:35 ET (primary reading, V1/V2).
- "First break bar" = the first 1-minute bar at or after 9:35 and before 11:00 that touches either trigger (alternative reading, V3/V4).
- Close side: long if that bar's close > OR high; short if its close < OR low; otherwise (close back inside the OR) skip ORB for the day.
  A close-side short must pass every live short filter (SPY regime, >= $10, Rule 201, below own VWAP); a close-side long every live long filter.
  If the chosen side is blocked, no ORB trade is taken (no fallback to the other side).
- Skip = no ORB signal for that ticker for the rest of the day; VWAP reclaim/rejection signals from 10:30 stay allowed and can still trade.
- Every other live rule is unchanged: OR width 0.3-2.5%, ORB entries until 11:00, stops at the other side of the OR, 2R target,
  breakeven at +1R, 2.5% stop cap, blackouts, flatten, fill model and same-bar stop-first.

## Universe and replay
- Universe: the harness's standard candidate universe, i.e. every gap candidate name-day in the catalyst study's events_all.csv
  (26,400 name-days, Jun 3, 2024 - Nov 30, 2026; |gap| >= 3%, prior close >= $5, ADV >= $50M, RVOL >= 2x; labeled and unlabeled),
  sha256 7e129d20d3b99ff920f578bf1eff657e50235361c6ca47b90ad0c256176e8cb5 (box copy; rebuilt by catalyst-events/build_events.py).
  Chosen over catalyst-labeled events.csv because the live book trades unlabeled gap days too and both-sides cases may be rare.
- Replay: catalyst-events/cat_sim.py (v1.1/v1.3 engine port), one ticker-day at a time, so book-level caps (top-8 watchlist, 3 trades/day,
  2 open, -4% daily stop) do not apply, as in the catalyst study. All setups (ORB and VWAP) are simulated, because a skipped ORB can be
  replaced by a later VWAP trade. Minute coverage >= 85%.
- Scored: every trade of the variant on that universe (ORB and VWAP), 2R target.

## Data
Robinhood minute bars are interpolated filler before about 2026-10-28, so they cannot replay this window. Verdict source: Alpaca **SIP**
1-minute bars (cached harness day files). Cross-check, never used for the verdict: Alpaca **IEX** 1-minute bars.

## Windows
Develop 2024-06-03 to 2025-06-30; lock dev results; test **once** on 2025-07-01 to 2026-11-30 (obs_run.py refuses a second test run).
Costs 0.05% per side, stressed 0.10% per side.
Disclosure: the Jul 2025-Nov 2026 window has been used by earlier studies of the baseline and of ORB as a whole (ORB was about flat to
negative there). The both-sides rule itself has not been tested on any window.

## Variants (6)
| ID | Rule |
|---|---|
| V0 | baseline: current engine (both-sides bar takes the long) |
| V1 | skip ORB for the day if the first 1-minute bar after the OR trades through both triggers (the proposal) |
| V2 | close-side on that first 1-minute bar (the alternative) |
| V3 | skip ORB for the day if the first break bar trades through both triggers |
| V4 | close-side on the first break bar |
| V5 | 5-minute reading of "first bar": if the first 5-minute bar after the OR (9:35-9:39) trades through both triggers, skip ORB signals at or after 9:40. Entries before 9:40 are kept, because the 5-minute bar is only complete at 9:40 (no look-ahead) |

## Scoring and pass bar (test window, SIP, 0.05% per side; all required)
- n >= 150 trades; expectancy >= +0.20R; day-clustered bootstrap 95% CI lower bound > 0 (10,000 resamples of sessions, seed 20261218);
  expectancy > 0 at 0.10% per side; positive in most calendar quarters;
- walk-forward (round2/passbar2.walk_forward, Jun 2024 - Nov 2026) and +/-1-step neighbor stability (passbar2.neighbor_stability),
  grid target {1.5R, 2R, 2.5R} x minimum |gap| {3%, 4%}.
- Also reported for every variant: dev results (not a gate), the number of both-sides cases (first-minute, first-break and first-5-minute,
  all simulated ticker-days and those with OR width OK, and how many the baseline traded as ORB), the number of ticker-days whose trade
  changed versus V0, and the difference versus V0 in expectancy with a paired day-clustered 95% CI.
- A variant that passes is only a proposal for Director; only the owner approves live rule changes. No retuning after seeing test results.
