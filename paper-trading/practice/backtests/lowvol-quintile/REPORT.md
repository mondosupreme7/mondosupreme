# Low-volatility quintile vs SPY: portfolio study (PAPER ONLY)

**Verdict: FAIL at the dev screen (2016-01 to 2020-12).** The 2021-01 to 2026-11 test was not run, and its returns were not examined.
Simulated money only; a study, not a rule change. Pre-registration: `PREREG.md` (committed first, 43ef3ad3), with Addenda A and B, which override the body.

## Pre-registration notes
- `PREREG.md` is byte-identical to the store copy of `prereg-lowvol-quintile-2026-12-19.md` (sha256 fce50602…), including Addenda A and B.
- The repo path named in the brief, `paper-trading/prereg-lowvol-quintile-2026-12-19.md`, does not exist on `main`, so no repo copy could be compared.
- Addendum B drops P2 and P3, leaving 4 variants: P0, P1, P4, P5. Only P0 can pass.

## 1. Tracking error and MDE (computed and saved before any performance number)
TE = annualized SD of monthly P0 − SPY returns. MDE (information ratio) = 2.8 / sqrt(years). File: `mde_tracking_error.json`.

| Window | Months | TE vs SPY | MDE (IR) | MDE as excess return | Corr with SPY |
|---|---|---|---|---|---|
| Dev 2016-01..2020-12 | 60 | 8.55% | 1.25 | 10.7%/yr | 0.86 |
| Test 2021-01..2026-11 (inputs only) | 71 | 12.91% | 1.15 | 14.9%/yr | 0.55 |
| Full 2016-01..2026-11 | 131 | 11.10% | 0.85 | 9.4%/yr | 0.71 |

The test-window row uses P0 and SPY monthly return differences only to measure dispersion. No test performance statistic was computed or viewed.

## 2. Coverage and loser bounds
Member-month coverage, by holding year (`coverage_by_year.csv`). Price coverage = PIT members with a price. Eligible share = members with ≥240 daily returns in the 252-session lookback ÷ all PIT members.

| Year | Price coverage | Eligible share |
|---|---|---|
| 2016 | 95.9% | 75.1% |
| 2017 | 98.8% | 97.8% |
| 2018 | 99.5% | 98.8% |
| 2019 | 99.7% | 99.1% |
| 2020 | 100.0% | 98.8% |
| 2021 | 100.0% | 99.5% |
| 2022 | 100.0% | 99.5% |
| 2023 | 100.0% | 99.7% |
| 2024 | 100.0% | 99.3% |
| 2025 | 100.0% | 99.8% |
| 2026 (to Nov) | 99.9% | 99.4% |

- **A.2 unpriced-member loser bound:** not triggered. Every year has price coverage ≥ 90%.
- **B.2 lookback loser bound:** applied. The eligible share is below 90% in the 12 holding months of 2016 (73.3% to 76.7%), and in no other month. In those months, 20% of the ineligible members (about 24 to 27 names, against a quintile of 74 to 78) were added at equal weight, each earning that month's worst eligible-member return, minus a round trip of costs. The bounded result decides the dev screen.

## 3. Dev screen, 2016-01 to 2020-12 (60 monthly periods)
Sharpe = monthly excess return over T-bills (^IRX), annualized. Max drawdown is on daily closes; the bounded series is monthly, so its drawdown is month-end.

| Cost/side | Series | CAGR | Sharpe | Max DD |
|---|---|---|---|---|
| 0.10% (verdict) | P0 raw | 13.13% | 0.879 | −34.8% |
| 0.10% (verdict) | **P0 bounded (B.2)** | **−3.32%** | **−0.184** | −47.5% (monthly) |
| 0.10% (verdict) | SPY | 15.33% | 0.864 | −33.8% |
| 0.05% (reference) | P0 raw / bounded / SPY | 13.25% / −3.16% / 15.34% | 0.887 / −0.174 / 0.865 | −34.8% / −47.3% / −33.8% |
| 0.15% (stress) | P0 raw / bounded / SPY | 13.00% / −3.49% / 15.31% | 0.871 / −0.194 / 0.864 | −34.8% / −47.8% / −33.8% |

Screen (A.1 + B.2, at 0.10%/side): bounded CAGR ≥ SPY CAGR − 1.0 pt and bounded Sharpe ≥ SPY Sharpe.
- CAGR: −3.32% vs 14.33% required. **Fail.**
- Sharpe: −0.184 vs 0.864 required. **Fail.**
- **Dev screen: FAIL.** The test window was not run.

The raw (unbounded) P0 would also miss the CAGR condition: it trails SPY by 2.20 points a year, more than the 1.0 allowed. Its Sharpe is slightly above SPY's (0.879 vs 0.864), and its max drawdown is slightly deeper (−34.8% vs −33.8%). So the verdict does not depend on the bound alone.

Calendar-year returns at 0.10%/side (`dev_calendar_years.csv`): P0 raw beat SPY in 2016 (15.1% vs 14.0%) and 2018 (−0.9% vs −6.8%). It trailed in 2017 (18.0% vs 21.3%), 2019 (29.0% vs 34.0%) and 2020 (6.7% vs 18.2%).

## 4. Variants and descriptive checks (dev, 0.10%/side; none can pass)
| Series | CAGR | Sharpe | Max DD (daily) |
|---|---|---|---|
| P1 inverse-vol weights | 13.04% | 0.876 | −34.8% |
| P4 lowest-beta quintile | 10.18% | 0.688 | −33.7% |
| P5 low-vol within top-half 12-1 momentum | 10.79% | 0.726 | −34.2% |
| SPLV buy-and-hold | 10.41% | 0.710 | −36.3% |
| USMV buy-and-hold | 12.69% | 0.862 | −33.1% |
| SPY buy-and-hold | 15.33% | 0.864 | −33.8% |

P2 and P3 were dropped by Addendum B and were not run. No variant came within 1 point of SPY's CAGR on dev.

## 5. Test window
Not run, because the dev screen failed. The section 8 pass-bar items, the random control, both halves, Jul 2025–Nov 2026, the block-bootstrap CI and the DSR therefore do not apply.

## 6. Data and method notes
- Prices are total return. Alpaca SIP daily bars with adjustment=all cover 2016-01-04 onward, plus Stock Trader's delisted backfill (`alpaca_missing/all.json`, adjustment=all). Yahoo v8 adjclose covers dates before 2016-01-04, scaled to the SIP level on the overlapping 2016 dates, and names missing from SIP. Per-symbol sources are in `sources.json`: 546 SIP+Yahoo, 190 SIP only, 7 backfill, 6 Yahoo only.
- Ticker reuse: 23 symbols whose price series starts more than 10 days after their last membership snapshot were treated as a different company, and that series was dropped. They count as unpriced. Price coverage stays ≥ 95.9% in every year.
- Membership: fja05680/sp500 snapshots, point-in-time, including removed names. The last snapshot is 2026-08-18 and is carried forward.
- Mechanics: rank at the month-end close; trade at the next open; open-to-open holding months; the Nov 2026 month ends at the 2026-12-01 open. Costs are charged on traded notional (buys + sells), including the initial buy. SPY pays the initial buy only.
- Pipeline: `study.py panel | coverage | te | dev | describe`. `study.py test` refuses to run because the dev screen failed.
- One implementation fix, made after dev results were seen and affecting P4 only: a selected name with no bar at the trade open (SCG in 2019-01, CTXS in 2022-10) is dropped and the weights are renormalized. Before the fix, P4 went to NaN from 2019-01. P0, P1 and P5 never selected such a name, so their results are unchanged.
