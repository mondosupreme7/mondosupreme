# Pass bar, round 2 (Dec 11, 2026, ET)

The existing bar is unchanged. It lives in `dt-backtest/scripts/evaluate.py` (study 1) and is copied in studies 2 and 4:
at least 150 trades, expR ≥ +0.20R at 0.05% per side, a day-clustered 95% CI low above 0, expR > 0 at 0.10% per side, and positive in most quarters.

Round 2 adds two more **required** conditions. A candidate passes only if it clears all three (`passbar2.combined`). The code is in `passbar2.py`, and the synthetic self-test is `test_passbar2.py`. These thresholds were fixed before any candidate was scored.

| Condition | How it is measured | Pass if |
|---|---|---|
| Walk-forward (`walk_forward`) | Rolling refit. On each 6-month train window, pick the grid point with the best expR (needs ≥ 30 train trades). Score the next 3 months out of sample with that point, then step 3 months. Pool all OOS trades. | Pooled OOS expR ≥ **+0.10R**, its day-clustered 95% CI low > 0, and more than half of the OOS segments have expR > 0 |
| Neighbor stability (`neighbor_stability`) | From the chosen point, move one grid step (±1) on each axis while holding the others, on the same window that chose the point | Center expR > 0, and **every** neighbor has ≥ 50 trades, expR > 0 and expR ≥ **50%** of the center's |

Rules of use
- Walk-forward and neighbor checks use only data before the forward holdout (see HOLDOUT.md, which comes from the measurement worker). They never read the holdout.
- The grid is pre-registered with the variant, with at most 6 variants per study. A one-point "grid" has no neighbors and fails the stability check, so a rule with no tunable parameter must state ±1-step alternatives for its fixed numbers.
- Costs work the same as the main bar. `r` is net of 0.05% per side, and the spread proxy in `regime_spread.py` is reported alongside.
- The walk-forward floor (+0.10R) is below the main +0.20R bar on purpose, because refit noise lowers OOS numbers. Use it as a consistency check, not a replacement for the main bar.
