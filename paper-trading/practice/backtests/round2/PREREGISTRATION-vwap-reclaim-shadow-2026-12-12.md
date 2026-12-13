# Pre-registration: shadow-log 5-minute VWAP-reclaim variant (paper only, informational, not advice)
Written Dec 12, 2026 (ET), **before any variant of this study was run on either window**. Nothing here has been simulated yet.

## Question (Director queue, item 2)
`shadow_log.py` records a shadow-only 5-minute VWAP-reclaim signal (`vwap_reclaim`) that is not a live setup. The live shadow log holds 1,206 such signals from Dec 7-11, 2026 (+0.034R, CI -0.107 to +0.180). Does the signal, traded as defined by the engine, pass the pass bar on the historical windows?

## Definition (the engine's own, `shadow_log.py` `_vwap_reclaim`, `_vwap_rows`, `_settle_reclaim`, `_walk`)
- Bars are 5-minute bars built from the 1-minute bars (`D.five_min`); session VWAP is `D.vwap_series` on those 5-minute bars.
- Long: the bar trades below VWAP (`l < vwap`) and closes above it (`c > vwap`), and is not the first bar of the session. Short is the mirror (`h > vwap`, `c < vwap`).
- One signal per symbol per side per session: the first such bar. Entry at the signal bar's close, with slippage against the trade.
- Stop: the signal bar's low (long) or high (short). The signal bar itself is not a stop.
- Settlement starts on the bar after the signal bar: exit at the stop if a later bar hits it (fill at the worse of the open and the stop, plus slippage), otherwise at the session close (last bar). If the signal is the last bar, exit at that close.
- R = signed (exit - entry) / |entry - stop|, with slippage inside entry and exit.
- **No live gates apply** (regime, blackout, caps, 2.5% stop cap, 2R target, breakeven): the shadow log applies none. A signal whose stop is on the wrong side of the slipped entry is dropped (R undefined).

## Universe and data
- The live shadow log scores the watchlist names, the screened-out names and the day's trades (Dec 7-11 alone: 379 symbols). The cached sessions (`dt-backtest/data/days`) hold 1-minute bars only for names with gap >= 3% **and** RVOL >= 2x (about 36 a day), so **this study uses that gap/RVOL universe**, plus the coverage filter below, not the shadow log's much larger list. This is a stated limitation, fixed before any run; fetching the wider universe is a different data build and is not done here.
- Primary: Alpaca IEX 1-minute regular-session bars, IEX coverage >= 85% (Study 1 / #217 spec). Sensitivity, reported and never used to choose: Alpaca SIP 1-minute bars (`days_sip`, coverage >= 85%). Robinhood is not used: its minute history starts about Oct 28, 2026 (probed in #217).

## Windows, costs, test-once
Dev Jun 1, 2024 to Jun 30, 2025; test Jul 1, 2025 to Nov 30, 2026, **run once**, after the dev results are committed. Costs 0.05% per side, stressed 0.10%.

## Prior knowledge disclosed
The live shadow log (+0.034R on 1,206 signals, 4 December sessions) is known; it did not choose any parameter. Study 1 and #217 report the baseline by setup: the **live** VWAP-reclaim long is +0.009R (203 trades, test). That is a different setup (3 prior bars on the wrong side, buy-stop at the signal bar high, live exits) and is not the signal tested here.

## Variants (6 of 6)
| ID | Rule |
|---|---|
| V0 | baseline: the live day-trade book, v1.1 (Study 1 / #217 harness), for reference |
| V1 | shadow reclaim, both sides, exact definition (the proposal) |
| V2 | shadow reclaim, long only |
| V3 | shadow reclaim, short only |
| V4 | shadow reclaim, both sides, but only signals whose bar starts at or after 10:30 ET (the live VWAP window start) |
| V5 | shadow reclaim, both sides, with the live exit rules: 2R target, breakeven at +1R, flatten 3:55 PM (12:55 on early closes) |

## Neighbors (stability only, not tuning; "+/-1 step" around each variant)
- Exit rule (grid for V1-V4): the shadow exit (stop or close); the live exit (2R target, breakeven at +1R); a 1.5R target with breakeven at +1R.
- Signal window (grid): no time filter; from 10:00; from 10:30.
- V5's exit neighbor is the shadow exit; its 1.5R target neighbor is also checked.
Each neighbor must have >= 50 trades, mean > 0 and >= 50% of the centre's mean (`passbar2.neighbor_stability`).

## Pass bar (test window, 0.05% per side, the variant's own trades) and all required
n >= 150; mean >= +0.20R; day-clustered 95% CI (10,000 resamples of sessions, seed 20261212) lower bound > 0; mean > 0 at 0.10% per side; positive in most calendar quarters; walk-forward (`passbar2.walk_forward`, rolling 6-month train / 3-month out of sample, Jun 2024 to Nov 2026, grid = exit rule x signal window, per side of the variant); neighbor stability as above. V0 is the reference and is not a candidate. A PASS would only mean a Director-reviewed proposal, never a rule change. The swing gates are untouched.

## Caveats stated in advance
- Six variants, two costs, two data sources: multiple-testing caveat.
- The 5-minute VWAP here is computed on 5-minute bars as the shadow log does; the live VWAP uses 1-minute bars.
- IEX prints are a partial view of the tape; VWAP and highs/lows differ from consolidated data. The SIP sensitivity is reported.
- Sizing does not matter for R; no position limits or daily caps are applied (the shadow log applies none), so trades can overlap.

## Frozen code (sha256, committed before the dev run)
- `recl_sim.py` d0612eb065c9e412bdd1661cf49a507cf0a7bf3404cc8a67425a162f1ab2be4c
- `recl_analyze.py` 4f51e7e41a5d68fc6f61252f277d1ce7f9d3a27df7c75ceb3bcff316bcb05081
