# Non-S&P 500 Volatility-Squeeze 20-Day High Breakout (20-day hold): SKIP at dev screen (paper only, simulated money, not advice)

Mon Dec 28, 2026 (ET). Study folder: `paper-trading/practice/backtests/sc-squeeze-bo-1228/`.
Pipeline: `study.py` (dev 2016–2020 only; `study.py test` refuses to run). Test window (2021–2026, including Jul 2025–Nov 2026) was **not opened**. No live rule, swing gate, harness or trading code changed.

## Summary table (dev 2016-01-01..2020-12-31, Alpaca SIP daily bars)

| Arm | Trades | Signal days | Non-overlap blocks | Block MDE IR | Gross | RT cost ($10k) | Net $10k 1x | Day LB95 | Block LB95 | Net $10k 2x | Exp R | +Quarters | Gross ex vs RC (200) | Gross ex vs SPY | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **primary ($5M)** | 23824 | 1101 | 59/62 | 0.356 | +0.642% | 1.127% | -0.485% | -0.910% | -1.889% | -1.612% | -0.121 | 8/19 | -0.058% | -0.472% | **SKIP** |
| sens1m ($1M, no-rescue) | 35169 | 1116 | 59/62 | 0.356 | +0.348% | 1.204% | -0.856% | -1.292% | -2.531% | -2.059% | -0.214 | 6/19 | -0.297% | -0.746% | SENSITIVITY, NO-RESCUE |

## Primary arm details
- **Distribution (gross):** mean +0.642%, median +0.244%, 10%-trimmed mean +0.310%.
- **Distribution (net $10k 1x):** win rate 46.3%, profit factor 0.89, cohort max drawdown -55.5%.
- **Controls:** same-date random control (200 seeds) mean +0.700% (95th pct +0.810%, strategy percentile 0.190); same-date equal-weight universe mean +0.700% (excess -0.058%, median excess -0.506%); SPY same timing +1.114% (gross excess -0.472%).
- **Cost model:** frozen `smallcap-costmodel-1226` (`study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`).

## By year (primary arm)

| Year | Coverage tag | Trades | Gross mean | Net $10k 1x mean |
|---|---|---:|---:|---:|
| 2016 | FLAG (<90% delisted cov) | 3051 | +0.947% | +0.016% |
| 2017 | FLAG (<90% delisted cov) | 4957 | +0.861% | -0.049% |
| 2018 | FLAG (<90% delisted cov) | 3727 | -1.179% | -2.235% |
| 2019 | FLAG (<90% delisted cov) | 5267 | +0.067% | -0.932% |
| 2020 | ok | 6822 | +1.785% | +0.275% |

## Verdict
**SKIP at dev pre-registration screen.** Gross mean (+0.642%) is wiped out by frozen $10k round-trip costs (1.127%), leaving net -0.485% (day LB95 -0.910%, block LB95 -1.889%, 8/19 quarters positive), and gross excess is negative against both the same-date random control (-0.058%) and SPY (-0.472%). Sensitivity $1M is worse (-0.856% net, -0.297% vs random). Test window (2021+) untouched.
