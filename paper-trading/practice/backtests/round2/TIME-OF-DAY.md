# Time-of-day study (V1-V6): all six FAIL

Dec 12, 2026 (ET). Simulated money only; paper research, not advice. Pre-registration: `PREREGISTRATION-time-of-day-2026-12-12.md` (committed first; Amendments 1 and 2 are dated and made before any result existed). Dev results were committed (`summary_tod_dev.json`, commit e61b036) before the test window was run; the test window ran once. Full numbers: `summary_tod.json`.

## Setup
- Universe U2 = SPY, QQQ, IWM + the 60-name CORE list (61 symbols); U1 = the three ETFs only (a survivorship guard, since CORE was picked recently). One trade per symbol per session per variant. 1R = 0.5 x 14-day ATR stop. Costs 0.05% per side, stressed 0.10%.
- Dev Jun 3, 2024 to Jun 30, 2025 (268 sessions). Test Jul 1, 2025 to Nov 30, 2026 (357 sessions). Day-clustered bootstrap 95% CI over sessions (10,000 resamples).
- Pass bar: at least 150 trades, mean at least +0.2R, CI lower bound above 0, mean above 0 at 0.10%, positive in most quarters, walk-forward and +/-1-step neighbors pass, U1 mean above 0.

## Test window result (U2, 0.05% per side)
| Variant | Trades | Mean R | 95% CI | Mean R @0.10% | Quarters + | U1 mean R | Verdict |
|---|---|---|---|---|---|---|---|
| V1 long at 10:00 if first 30 min up, hold to close | 10,393 | -0.087 | [-0.132, -0.043] | -0.157 | 0/6 | -0.180 | FAIL |
| V2 fade the first 30 min, 10:00 to close | 20,726 | -0.062 | [-0.086, -0.038] | -0.132 | 0/6 | -0.149 | FAIL |
| V3 sign of open-to-15:00 move, enter close, exit next open | 20,011 | -0.063 | [-0.098, -0.029] | -0.134 | 0/6 | -0.145 | FAIL |
| V4 fade a 9:30-11:30 move over 1 ATR, 11:30 to 13:30 | 1,042 | -0.136 | [-0.196, -0.074] | -0.211 | 0/6 | -0.303 (33 trades) | FAIL |
| V5 V1 only above the 200-day SMA | 6,499 | -0.096 | [-0.143, -0.048] | -0.169 | 1/6 | -0.191 | FAIL |
| V6 V3 only on above-20-day-average volume | 8,592 | -0.067 | [-0.126, -0.012] | -0.140 | 0/6 | -0.186 | FAIL |

Every variant fails every economic check (mean, CI, stressed costs, quarters, walk-forward, neighbors, U1). All six CI upper bounds are below 0, so the losses are statistically real and mostly cost-driven.

## Dev window (for the record, locked before test)
V1 -0.019R [-0.084, 0.052]; V2 -0.094R; V3 -0.051R; V4 -0.107R (642 trades); V5 -0.047R; V6 -0.005R [-0.087, 0.084]. None reached +0.2R on dev either. Dev and test agree in sign, so there is no dev/test reversal to chase.

## Walk-forward (rolling 6-month train, 3-month out of sample, over the full span)
All six negative: V1 -0.055R, V2 -0.078R, V5 -0.072R, V3 -0.056R, V4 -0.137R, V6 -0.047R (V6 CI [-0.101, +0.006] is the only one touching 0).

## Neighbors (stability only, not tuning)
All neighbors are negative too (V1/V2/V5 at 15 and 45 minutes, V3 at 14:30 and 15:30, V4 at 0.75 and 1.25 ATR, V6 at 10 and 40 days): -0.057R to -0.140R. Failure is not a parameter-choice artifact.

## Direction split (test)
V3 long (follow an up move overnight) is flat at -0.003R and V6 long +0.019R; the shorts lose (-0.121R, -0.146R). That is a hint, not a result: it was not pre-registered, it is far below +0.2R, and it would need its own study.

## Data sources
- Intraday: Alpaca IEX 1-minute bars (adjustment=all, regular session), 61 symbols, fetched by the GitHub Actions workflow `tod-fetch.yml` and downloaded as a 3-day artifact (the Alpaca API was unreachable from the box and in maintenance 2-8 PM ET on Dec 12). Not committed.
- Daily bars (ATR, 200-day SMA, volume averages): Robinhood `get_equity_historicals` (read-only, interval day, adjustment split) for SPY, real data from Jul 2023 (860 sessions); Alpaca SIP daily (split-adjusted) for the other 60 symbols (Amendment 1). Robinhood minute bars only exist from about Oct 28, 2026, so they were not used.
- Workflow trigger: a `push` trigger limited to branch `time-of-day-study` and to the workflow's own path and fetch script, plus `workflow_dispatch`, because `workflow_dispatch` is unavailable for a workflow not on the default branch. The runs used the push trigger. Permissions: contents read only. Secrets were never printed.

## Caveats
- IEX is a single venue: opens and closes are first/last IEX prints, not auction prices. This matters most for V3/V6 (next-open exit) and for the close exits of V1/V2/V5. Missing bars are tolerated within 2 minutes.
- CORE was chosen recently, which flatters long-only variants; U1 is the guard, and U1 is worse everywhere.
- 1R is a 0.5 ATR stop on a hold-to-close or overnight idea, so 0.05% per side of cost is a large fraction of 1R on low-volatility days; that is the mechanism for most of the loss and is part of the finding, not an artifact.
- Six variants, two universes and two costs were tested; with every result negative, the multiple-testing caveat does not rescue anything.
- Amendment 2: `tod_sim.py` memory fix (reads arrays once), output unchanged.

## Conclusion
No time-of-day edge on these definitions. Nothing here should change any live rule. Stock Trader's swing gates are untouched.
