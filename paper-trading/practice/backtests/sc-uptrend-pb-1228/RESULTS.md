# Non-S&P 500 Pullback-in-Uptrend Short-Term Mean Reversion (5-day hold): SKIP at dev screen (paper only, simulated money, not advice)

Mon Dec 28, 2026 (ET). Study folder: `paper-trading/practice/backtests/sc-uptrend-pb-1228/`.
Pipeline: `study.py` (dev 2016–2020 only; `study.py test` refuses to run). Test window (2021–2026, including Jul 2025–Nov 2026) was **not opened**. No live rule, swing gate, harness or trading code changed.

## Summary table (dev 2016-01-01..2020-12-31, Alpaca SIP daily bars)

| Arm | Trades | Signal days | Non-overlap blocks | Block MDE IR | Gross | RT cost ($10k) | Net $10k 1x | Day LB95 | Block LB95 | Net $10k 2x | Exp R | +Quarters | Gross ex vs RC (200) | Gross ex vs SPY | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **primary ($5M)** | 62101 | 1169 | 235/251 | 0.177 | +0.321% | 1.349% | -1.028% | -1.472% | -1.032% | -2.377% | -0.343 | 5/19 | +0.171% | +0.062% | **SKIP** |
| sens1m ($1M, no-rescue) | 86515 | 1169 | 235/251 | 0.177 | +0.255% | 1.418% | -1.163% | -1.566% | -1.236% | -2.581% | -0.388 | 3/19 | +0.093% | -0.029% | SENSITIVITY, NO-RESCUE |

## Primary arm details
- **Distribution (gross):** mean +0.321%, median +0.429%, 10%-trimmed mean +0.379%.
- **Distribution (net $10k 1x):** win rate 44.2%, profit factor 0.68, cohort max drawdown -80.6%.
- **Controls:** same-date random control (200 seeds) mean +0.150% (95th pct +0.190%, strategy percentile 1.000); same-date equal-weight universe mean +0.150% (excess +0.170%, median excess +0.035%); SPY same timing +0.258% (gross excess +0.062%).
- **Cost model:** frozen `smallcap-costmodel-1226` (`study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`).

## By year (primary arm)

| Year | Coverage tag | Trades | Gross mean | Net $10k 1x mean |
|---|---|---:|---:|---:|
| 2016 | FLAG (<90% delisted cov) | 8444 | +0.817% | -0.391% |
| 2017 | FLAG (<90% delisted cov) | 8978 | +0.475% | -0.777% |
| 2018 | FLAG (<90% delisted cov) | 13187 | -0.391% | -1.711% |
| 2019 | FLAG (<90% delisted cov) | 10273 | +0.534% | -0.741% |
| 2020 | ok | 21219 | +0.397% | -1.102% |

## Verdict
**SKIP at dev pre-registration screen.** Gross mean (+0.321%) misses the +0.400% floor, and although there is a statistically consistent +0.171% gross bounce over the same-date random control (100th percentile of 200 seeds), it is below the +0.400% excess bar and roughly 8x smaller than the 1.349% frozen $10k round-trip cost, leaving net -1.028% (5/19 quarters positive). Sensitivity $1M is worse (-1.163% net, +0.093% vs random). Test window (2021+) untouched.
