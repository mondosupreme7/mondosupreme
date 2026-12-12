# Pre-registration: ORB shorts only, day-trade book (paper only, informational, not advice)
Written Dec 12, 2026 (ET), **before any variant of this study was run**. Nothing here has been simulated for this study.

## Question (Director queue, item 3)
Would the day-trade book do better if it traded **only ORB shorts** (no ORB longs, no VWAP setups)?

## Prior knowledge disclosed up front: the test window is NOT fresh for this idea
Study 1 (#194/#201) and the #217 report already broke the baseline down by setup and side on the **same Jul 2025-Nov 2026 test window**: **ORB short +0.174R on 180 trades (test)**, and **-0.061R in dev**. Study 1's SIP comparison found ORB short -0.05R (119 trades) on SIP bars, so the IEX number did not survive a change of data source. So the test result of this study is **not a fresh out-of-sample test**; it is a re-examination of a subgroup that was already seen, and it is reported as such. The dev window (Jun 2024-Jun 2025) is the only window that was not broken down for this subgroup in a way that chose anything, but it too was reported (-0.061R). No parameter here is chosen from those numbers.

## Rules and harness
- `study1-sip/sim.py` (the v1.1 engine port used by Study 1 / #217), with one added switch, `orb_shorts_only`: any signal that is not an ORB short is skipped (the name can still trade later if an ORB short appears). All live gates stay: SPY regime for shorts, price >= $10, Rule 201, own price below VWAP, blackout, OR width, 2.5% stop cap, max 3 trades / 2 open, -4% day stop, 2R target, breakeven at +1R, flatten. Nothing is loosened.
- Data: Alpaca IEX 1-minute bars, coverage >= 85% (primary). Sensitivity, reported, never used to choose: SIP 1-minute bars, coverage >= 85%. Robinhood not used (minute history starts about Oct 28, 2026).
- Windows: dev Jun 1, 2024 to Jun 30, 2025; test Jul 1, 2025 to Nov 30, 2026, **run once**, after the dev results are committed. Costs 0.05% per side, stressed 0.10%.
- Scoring: the whole book of the variant (its own trades), since this is a restriction of the book, not a gate that unlocks trades.

## Variants (4 of 6)
| ID | Rule |
|---|---|
| V0 | baseline v1.1 (all setups) |
| V1 | ORB shorts only, live exits (2R target, breakeven at +1R) - the proposal |
| V2 | ORB shorts only, no 2R target (exit at stop, breakeven or flatten) |
| V3 | ORB shorts only, live exits, and the day's trade cap raised from 3 to 5 (open cap 2 to 3) |

## Neighbors (stability only)
Target: 1.5R, 2R (centre), 2.5R, and none. Trade cap: 3 (centre), 4, 5. Each neighbor needs >= 50 trades, mean > 0 and >= 50% of the centre's mean. Walk-forward uses the grid target x trade cap.

## Pass bar (test window, 0.05% per side) and all required
n >= 150; mean >= +0.20R; day-clustered 95% CI (10,000 resamples of sessions, seed 20261212) lower bound > 0; mean > 0 at 0.10% per side; positive in most calendar quarters; walk-forward (`passbar2.walk_forward`, Jun 2024 to Nov 2026); neighbor stability. Because the test window was already seen for this subgroup, even a PASS would not count as fresh evidence and would need a forward check. A PASS would only mean a Director-reviewed proposal. The swing gates are untouched.

## Caveats
The ORB short subgroup of the baseline is not identical to an ORB-shorts-only book: dropping the other setups frees trade slots and changes which ORB shorts are taken. Both are reported.

## Frozen code (sha256, committed before the dev run)
- `orb_sim.py` c6837cc313ff8dfd207a9682fec90acdefbe4942872cb61fade3e2d298ff5f1e
- `orb_run.py` 2112a66a90001c8d0944e5d088fa53d16fa961be83ee08117463b89f8fbde41a
- `orb_analyze.py` 8f2114e5398201a725cf4c9ab80ba5e12045882e263376ea8f4a4259a5fbc665
With every switch off, `orb_sim.py` reproduces `study1-sip/sim.py` (checked on 8 March 2025 sessions, no mismatch).
