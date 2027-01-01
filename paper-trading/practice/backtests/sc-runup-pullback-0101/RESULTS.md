# SKIP note: Non-S&P 500 Post-Catalyst Surge First-Red-Day Continuation (20-day hold) (`sc-runup-pullback-0101`)

Written Fri Jan 1, 2027 (ET). Dev window only (2016-01-01..2020-12-31). No bar dated 2021-01-01 or later was loaded or read. Simulated paper-trading research only; no live rule, swing gate or trading code changed.

## Verdict: SKIP at the dev pre-registration cost/excess screen

The study stopped before pre-registration. No `PREREG.md` was frozen, no extra variants were tuned, and the 2021+ test window remains locked and untouched.

## Pick & rule (locked before looking at any data)
- **Source:** Strategy Tester (event-driven post-catalyst surge digestion & profit-taking liquidity-provision angle; distinct from Dec 28 5d uptrend pullback and Dec 31 gap-and-go chase; locked in `PICKS.md` before any dev read).
- **Universe:** Point-in-time non-S&P 500 US common stocks (`drop_sp500=True`) from the shared small-cap table (`/workspace/smallcap-universe/table/`, Alpaca SIP daily bars including delisted names).
- **Eligibility:** Primary = prior close `>= $5` and prior 20-day median dollar volume `>= $5M` (`eligible_5m`).
- **Rule:** Long at signal-day close when prior 5-day surge `+25% <= ret5[t-1] <= +150%`, 5-day mean dollar volume `>= 2.0 * prior_adv20[t-5]`, `ret1[t-1] > 0`, first controlled red day `-12% <= ret1[t] <= -3%`, and close holds above the midpoint of the 5-day surge. Exit at close 20 trading days later.
- **Costs:** Frozen `smallcap-costmodel-1226` (PR #462, `study.py` sha256 `405b1f16c5cb65966f4a051c6edb4abc92f7e6401ebf1739b0be13c2ce6cd8f9`), never recalibrated. Primary $10k (1x) plus 2x stress.

## Dev cost/excess check (primary arm, 2016–2020)

| measure | value | bar | result |
|---|---:|---:|---|
| trades | 1,107 (518 signal days, 63 blocks) | >= 150 | PASS |
| MDE IR (63 non-overlapping 20d blocks) | 0.353 | <= 0.80 | PASS |
| gross mean per trade | +4.246% (median +0.370%) | >= +0.400% | PASS |
| gross excess vs same-date random (200 seeds) | +1.591% (random +2.655%, 100th pct) | >= +0.500% | PASS |
| mean RT cost ($10k 1x) | 2.546% | frozen | — |
| net $10k 1x mean per trade | +1.700% (median -1.979%, trim10 -0.282%) | > 0% | PASS |
| net excess vs same-date random ($10k 1x) | -0.955% | >= +0.400% | **FAIL** |
| net $10k 2x stress | -0.846% | > 0% | **FAIL** |
| day-clustered LB95 (net $10k 1x) | -1.561% | > 0% | **FAIL** |
| positive quarters (net $10k 1x) | 10/20 (50.0%) | > 50% | **FAIL** |
| gross excess vs SPY | +2.376% (SPY +1.870%) | >= +0.400% | PASS |

- **By year (dev, net $10k 1x):** 2016 FLAG +0.471% (n=132), 2017 FLAG -0.206% (n=127), 2018 FLAG -0.950% (n=138), 2019 FLAG +2.533% (n=153), 2020 ok +2.854% (n=557).
- **Conclusion:** Although gross excess vs random was +1.591%, post-surge volatility pushed the frozen round-trip spread/impact cost to 2.546%, leaving net excess vs random at -0.955% (median net -1.979%, LB95 -1.561%, 2x stress -0.846%, and half the sample in 2020). Stopped at dev cost screen; test window untouched.
