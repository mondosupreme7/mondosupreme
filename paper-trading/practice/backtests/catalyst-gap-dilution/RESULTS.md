# Catalyst gap-up swing with spread and dilution filters: results (paper only)

**Verdict: STOPPED AT POST-PUBLICATION SCREEN.** On the dev window (2016-01-01 to 2020-12-31), P0 made 6,796 trades with an expectancy of **+0.0388R at 0.10%/side**. That is at or below the +0.05R stop line, so the study stops here. The test window (2021-01-01 to 2026-11-30) and the Jul 2025 to Nov 2026 sub-window were **not touched**. No rule change is proposed. Swing entries stay paused and the swing gates are unchanged.

Pre-registration: `PREREG.md` in this folder. It holds Stock Trader's text plus the added constraints, and was committed as `f3045ac` before any price data was pulled.

## Screen rule (added constraint 2)
Run the unfiltered gap control and P0 on dev only. STOP if P0's dev expectancy at 0.10%/side is <= +0.05R, or if P0 has fewer than 75 trades.

## Dev results (2016-2020, Alpaca SIP)

| Set | Trades | E[R] 0.05%/side [day-clustered 95% CI] | E[R] 0.10%/side [day-clustered 95% CI] | Excess vs SPY, 0.10% | Positive quarters, 0.10% | DSR (3 trials) |
|---|---|---|---|---|---|---|
| Unfiltered gap control | 10,162 | +0.1031 [-0.0047, +0.2148] | +0.0638 [-0.0438, +0.1752] | -0.033% | 11/20 | 0.871 |
| **P0 (primary)** | **6,796** | +0.0797 [-0.0186, +0.1797] | **+0.0388 [-0.0594, +0.1384]** | -0.168% | 10/20 | 0.647 |
| P1 (20-session time stop), dev only, record | 6,796 | +0.1539 [+0.0106, +0.3174] | +0.1129 [-0.0302, +0.2762] | -0.155% | 11/20 | 0.987 |
| P2 (earnings 8-K Item 2.02 only), dev only, record | 3,335 | +0.0360 [-0.0461, +0.1209] | -0.0026 [-0.0846, +0.0824] | -0.227% | 11/20 | 0.177 |
| Diagnostic: spread <= 0.3% only | 7,016 | +0.0863 | +0.0453 [-0.0521, +0.1441] | -0.179% | 11/20 | 0.727 |
| Diagnostic: no dilution flag only | 8,625 | +0.1101 | +0.0701 [-0.0451, +0.1896] | +0.062% | 12/20 | 0.890 |

- **MDE (section 8.3), locked before returns were computed:** n_P0 = 6,796, so MDE = 1.96 x 1.239 x sqrt(1.13) / sqrt(6796) = **0.0313R**. The observed +0.0388R is above the MDE but below the +0.05R screen line. The sample is not the limiting factor.
- **P0 minus unfiltered control, 0.10%:** -0.0251R, day-clustered 95% CI [-0.0907, +0.0336]. At 0.05%: -0.0234R [-0.0888, +0.0352]. The spread and dilution filters made results slightly worse, not better.
- **Any-eligible-day control (same names, same entry, stop, exit and costs, random non-gap days, 1,000 draws):** at 0.10%, the control mean is +0.0276R and p = 0.41. At 0.05%, the control mean is +0.1053R and p = 0.70. P0 does not beat random eligible days.
- **P0 by year, 0.10%:** 2016 +0.196R (n=1,117), 2017 +0.006R (1,112), 2018 -0.071R (1,286), 2019 +0.004R (1,399), 2020 +0.065R (1,882). Quarterly detail is in `quarters_dev.csv`.
- **P0 exits:** stop 3,241, stop gap-through at the open 597, 8-session time exit 2,953, last bar before delisting 4, no next bar 1.
- P1 and P2 are dev-only records. Only P0 could pass, and P1's dev CI at 0.10% still includes 0.

## Data repairs made before the final screen (no returns were used to choose them)
The first dev pass gave P0 n = 7,002 and +0.0454R at 0.10%/side, which also stops. Two EDGAR data problems were then fixed, and the screen was recomputed:
1. **Delisted symbols without a CIK.** SEC's current ticker lists omit delisted issuers, so 1,723 unfiltered events (566 symbols) had no CIK and could not be checked for dilution. They were mapped with SEC `cik-lookup-data.txt`, EDGAR full-text search ("under the symbol X"), and the EDGAR names and former names in the submissions JSON. Wrong automatic picks were dropped after review. Result: 1,649 of 1,723 events mapped. **74 events (45 symbols) remain unmapped**, and their dilution flag rests only on what was found. Many are notes, funds or ETNs that slipped through the universe filter.
2. **XBRL share-count unit errors.** Some `dei:EntityCommonStockSharesOutstanding` values are filed x1,000 or x1,000,000 off, or are implausible (for example 1,000 or 13,001). These caused false "shares up > 10%" flags. Values were rescaled when they sat near 1e3 or 1e6 times their neighbours or the series median, and implausible counts were dropped.
After the repair, 1,537 events carry the dilution flag (519 from a filing in the prior 30 days, 1,157 from share growth), up from 1,284. P0 went from +0.0454R to +0.0388R, so the verdict did not change.

## Data sources
- Daily bars, prior close, gap, RVOL and exits: **Alpaca historical SIP** daily bars. Split-adjusted bars were used for returns and R. Raw bars were used for the prior close > $5 test.
- SPY benchmark: Alpaca SIP daily bars, adjustment=all.
- Spread: **Alpaca SIP NBBO quotes**, the last valid quote at or before 15:59:00 ET on the entry day. No quote timestamp is after 15:59. 1 of 8,878 non-dilution events had no valid quote, so it is excluded from P0.
- Dilution and earnings flags: **SEC EDGAR** submissions JSON (forms and acceptance timestamps, counted only if before 16:00 ET on the entry day) and XBRL company concept `dei:EntityCommonStockSharesOutstanding`. Share changes are split-adjusted with the raw/split close ratio.
- Universe: Alpaca asset list, active and inactive, US exchanges. ETFs, ETNs, funds, warrants, units, rights and preferreds were removed by name and symbol rules. The filter is imperfect (see repair 1).

## Not tested
- The test window 2021-01-01 to 2026-11-30 and the Jul 2025 to Nov 2026 sub-window, because the study stopped at the screen.
- P2 uses only 8-K Item 2.02 accepted between the prior close and the entry close. No earnings calendar was used.
- No IEX data was used.

## Files
- `results_dev.csv`, `quarters_dev.csv`, `summary_dev.json`: dev results.
- `study_dev_bars_edgar.py`, `study_dev_quotes_screen.py`: dev pipeline (bars, candidates, EDGAR flags, SIP quotes, screen).
- `repair_*.py`: EDGAR CIK repair, flag recomputation and repaired screen.
- Data caches stay outside the repo. The event-level CSV (about 1.5 MB) is not committed, to keep the PR small. It can be regenerated from the scripts.
