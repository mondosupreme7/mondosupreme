# Non-S&P 500 Low-Volatility Intermediate Momentum (40-day hold): SKIP at dev screen (paper only, simulated money, not advice)

Mon Dec 28, 2026 (ET). Study folder: `paper-trading/practice/backtests/sc-quiet-mom-1228/`.
Pipeline: `study.py` (dev 2016–2020 only; `study.py test` refuses to run). Test window (2021–2026, including Jul 2025–Nov 2026) was **not opened**. No live rule, swing gate, harness or trading code changed.

## Summary table (dev 2016-01-01..2020-12-31, Alpaca SIP daily bars)

| Arm | Trades | Signal days | Non-overlap blocks | Block MDE IR | Gross | RT cost ($10k) | Net $10k 1x | Day LB95 | Block LB95 | Net $10k 2x | Exp R | +Quarters | Gross ex vs RC (200) | Gross ex vs SPY | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **primary ($5M)** | 26673 | 236 | 31/31 | 0.503 | +3.062% | 0.977% | +2.086% | +0.918% | -0.138% | +1.109% | 0.417 | 14/19 | -0.126% | +0.208% | **SKIP** |
| sens1m ($1M, no-rescue) | 36558 | 236 | 31/31 | 0.503 | +2.943% | 1.012% | +1.931% | +0.854% | -0.262% | +0.919% | 0.386 | 13/19 | -0.114% | +0.065% | SENSITIVITY, NO-RESCUE |

## Primary arm details
- **Distribution (gross):** mean +3.062%, median +1.828%, 10%-trimmed mean +2.657%.
- **Distribution (net $10k 1x):** win rate 55.7%, profit factor 1.49, cohort max drawdown -22.1%.
- **Controls:** same-date random control (200 seeds) mean +3.188% (95th pct +3.339%, strategy percentile 0.100); same-date equal-weight universe mean +3.192% (excess -0.130%, median excess -0.611%); SPY same timing +2.854% (gross excess +0.208%).
- **Cost model:** frozen `smallcap-costmodel-1226` (`study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`).

## By year (primary arm)

| Year | Coverage tag | Trades | Gross mean | Net $10k 1x mean |
|---|---|---:|---:|---:|
| 2016 | FLAG (<90% delisted cov) | 3826 | +2.954% | +2.167% |
| 2017 | FLAG (<90% delisted cov) | 5538 | +2.717% | +1.955% |
| 2018 | FLAG (<90% delisted cov) | 5742 | +0.141% | -0.786% |
| 2019 | FLAG (<90% delisted cov) | 6557 | +1.999% | +1.186% |
| 2020 | ok | 5010 | +8.267% | +6.636% |

## Verdict
**SKIP at dev pre-registration screen.** Although absolute dev returns are positive (+3.062% gross, +2.086% net $10k 1x), the signal underperforms the same-date random control (-0.126% gross excess vs +0.400% bar) and fails the SPY excess bar (+0.208% vs +0.400%), with non-overlapping 40-day block LB95 of -0.138%. The apparent return is market/small-cap beta rather than stock-selection alpha. Sensitivity $1M confirms the same (-0.114% vs random). Test window (2021+) untouched.
