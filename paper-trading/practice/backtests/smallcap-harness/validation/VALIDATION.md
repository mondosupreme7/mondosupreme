# Harness validation (dev 2016-2020 only)

Run with `validation/validate_dev.py`. Only bars up to 2020-12-31 were read. Primary arm (price >= $5, 20-day median dollar volume >= $5M). 200 random-control seeds. Close entry, close exit.

## (a) Pure-random signal

20 random eligible names on each of 1,238 dev trading days, long, 5-day hold: 24,760 trades.

| metric | value |
|---|---|
| gross mean | +0.304% |
| excess vs same-date random control | -0.026% |
| excess vs equal-weight universe | -0.026% |
| excess vs SPY | +0.005% |
| random control 95th percentile | +0.391% |
| net $10k | -0.788% |
| net $10k at 2x | -1.880% |
| verdict | FAIL (as expected) |

Excess vs the random control is about zero, and the result is negative after costs. Pass.

## (b) Known dev numbers: weekly loser reversal

Scout screen (runs/2026-12-26-smallcap-fast-refocus.md): week-end signal, bottom decile, close to close, excess vs same-date equal-weight eligible universe.

| study | harness trades | harness excess vs EW | scout excess | harness median excess | scout median excess |
|---|---|---|---|---|---|
| 5-day losers, 5-day hold | 54,079 | +0.195% | +0.197% | -0.053% | -0.087% |
| 5-day losers, 10-day hold | 53,843 | +0.315% | +0.343% | -0.013% | -0.088% |
| 20-day losers, 5-day hold | 53,840 | +0.285% | +0.328% | +0.020% | +0.007% |
| 20-day losers, 10-day hold | 53,602 | +0.482% | +0.522% | +0.127% | +0.062% |

Excess vs the same-date random control: +0.197%, +0.317%, +0.286%, +0.483%.

Approximate match. Differences:
- The harness universe is the SEC fails-to-deliver listed-common universe and keeps S&P 500 members; the scout screen excluded point-in-time S&P 500 members. Harness trade counts are about 25% higher.
- Harness liquidity uses the 20-day median dollar volume (cost-model spec); the scout used the 20-day mean.
- Harness prices are split-adjusted only; the scout panel used dividend-adjusted prices.
- Harness drops trades whose exit would fall after 2020-12-31 (about 480-720 per study) so dev never reads 2021 bars; the scout allowed those exits.
- Both drop signal days with |1-day return| > 60% or volume < 1,000.

All four reversal studies fail the harness pass bar after frozen costs: net $10k is -0.884%, -0.456%, -0.802% and -0.291%; mean round-trip cost at $10k is about 1.41%. This agrees with the scout's decision to drop them and with the rule that the 20-day loser reversal stays dropped.

## Runtime

Panel load 4.2 s. Random-signal study 29.7 s. Four reversal studies 69.7 s total (14.7-18.5 s each). Single process.

## Offline checks

`test_harness.py`: 7 tests pass (test lock refuses without flag, without commit, with wrong sha, and after edits; gap-through stop fills at the open; intraday stop fills at the stop; short gap stop; delisting exit at last close; overnight and intraday timing; frozen cost formula and floor).
