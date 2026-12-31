# Results: Non-S&P 500 Catalyst Gap-and-Go Drift (`sc-gap-pead-1231`)

Run Thu Dec 31, 2026 (ET). Simulated paper-trading research only; no live rule, swing gate or trading code changed.
- **Pre-registration:** `PREREG.md` committed alone first (sha256 `6f59eb053d38c2215a040f236548df8c3b80199aa48826050ad655b12f04e37e`).
- **Data source:** Shared small-cap daily table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars, SEC FTD listed common-stock universe including delisted names, `drop_sp500=True`).
- **Cost model:** Frozen `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), never recalibrated.

## Final Verdict: **FAIL** (out-of-sample test 2021-01-01..2026-11-30)

Although V1 (primary) and all five ±1-step neighbours passed every dev screen on 2016–2020, the signal reversed completely on the untouched 2021–2026 test window. Every variant (V1–V6) and the $1M sensitivity arm finished deeply negative after costs, trailed the same-date random control and SPY, and failed the Jul 2025–Nov 2026 sub-window check. Nothing goes to the paper books.

## Primary Variant (V1: gap >= +8%, green close, dv >= 3x ADV20, 60d hold)

| Metric | Dev (2016–2020) | Test (2021–2026) | Pass Bar (Test) | Result |
|---|---:|---:|---:|---|
| Trades (delisted exits) | 1,647 (64) | 3,071 (95) | >= 150 | PASS |
| Gross mean / trade | +5.906% | -1.800% | >= +0.400% | FAIL |
| Mean RT cost ($10k 1x) | 1.555% | 1.848% | — | — |
| Net $10k 1x mean | +4.350% | -3.648% | > 0 | FAIL |
| Net $10k 1x median / top-1% trim | +0.670% / +2.258% | -3.953% / -5.396% | — | — |
| Expectancy (r_equiv = 5%) | +0.870 R | -0.730 R | >= +0.200 R | FAIL |
| Day-clustered LB95 (net $10k 1x) | +2.205% | -5.372% | > 0 | FAIL |
| Non-overlapping 60d block LB95 | +1.391% (21 blk) | -7.601% (25 blk) | > 0 | FAIL |
| Net $10k 2x stress mean | +2.795% | -5.495% | > 0 | FAIL |
| Flat 0.10%/side stress mean | +5.706% | -2.000% | > 0 | FAIL |
| Win rate / Avg win / Avg loss | 52.2% / +24.60% / -17.72% | 42.5% / +24.53% / -24.50% | — | — |
| Profit factor (net $10k 1x) | 1.51 | 0.74 | — | — |
| Positive quarters (net $10k 1x) | 15/20 (75%) | 8/24 (33%) | > 50% | FAIL |
| Cohort max drawdown (net $10k) | -7.6% | -64.8% | — | — |
| Worst losing streak (trades) | 19 | 47 | — | — |
| Avg hold (sessions) | 59.05 | 59.23 | — | — |
| Same-date random (200 seeds) mean | +3.387% | +1.437% | — | — |
| Gross excess vs random | +2.519% (100th pct) | -3.237% (0th pct) | >= +0.400% | FAIL |
| SPY same-timing mean / excess | +3.517% / +2.389% | +3.231% / -5.030% | >= +0.400% | FAIL |
| Jul 2025–Nov 2026 slice (net $10k) | — | -0.579% (n=872, gross +1.352%) | > 0 | FAIL |

### Test Per-Year Breakdown (V1 Primary, 2021–2026)
- 2021 (ok): n=545, gross -12.216%, net $10k 1x -14.448%, 2x -16.679%
- 2022 (ok): n=357, gross -5.161%, net $10k 1x -7.126%, 2x -9.091%
- 2023 (ok): n=426, gross +3.740%, net $10k 1x +2.300%, 2x +0.859%
- 2024 (ok): n=600, gross -0.271%, net $10k 1x -1.831%, 2x -3.392%
- 2025 (ok): n=667, gross +2.798%, net $10k 1x +0.891%, 2x -1.017%
- 2026 (ok): n=476, gross -0.682%, net $10k 1x -2.644%, 2x -4.607%

## Pre-Registered Neighbour Variants (Test Window 2021–2026, Primary $5M Arm)

| Variant | Gross | Net $10k 1x | Net $10k 2x | 0.10%/side | Expectancy | Day LB95 | 60d/40d Blk LB95 | Gross vs Rand |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **V1_primary** (gap>=8%, 3x, 60d) | -1.800% | -3.648% | -5.495% | -2.000% | -0.730R | -5.372% | -7.601% | -3.237% |
| V2_gap6 (gap>=6%, 3x, 60d) | -2.152% | -3.976% | -5.800% | -2.352% | -0.795R | -5.511% | -7.700% | -3.519% |
| V3_gap10 (gap>=10%, 3x, 60d) | -1.386% | -3.277% | -5.169% | -1.586% | -0.655R | -5.345% | -7.500% | -3.039% |
| V4_hold40 (gap>=8%, 3x, 40d) | -2.203% | -4.078% | -5.954% | -2.403% | -0.816R | -5.534% | -7.357% | -2.798% |
| V5_vol2x (gap>=8%, 2x, 60d) | -1.599% | -3.479% | -5.359% | -1.799% | -0.696R | -5.201% | -7.527% | -3.172% |
| V6_vol4x (gap>=8%, 4x, 60d) | -2.284% | -4.134% | -5.984% | -2.484% | -0.827R | -6.003% | -7.629% | -3.593% |

- **Sensitivity $1M (no-rescue, V1):** Test n=4,126, gross -1.957%, net $10k 1x -3.899% (-0.780R), LB95 -5.460%, gross excess vs random -3.188%, Jul 2025–Nov 2026 -1.352% net. Also FAIL.

## Takeaway
Price-inferred gap-and-go volume shocks outside the S&P 500 exhibited strong 2016–2020 drift (amplified by 2020's post-COVID growth rally) but suffered severe post-gap mean reversion in 2021–2026 (especially 2021–2022 and 2024/2026). The test window is now spent for this family; the study is closed as **FAIL**.
