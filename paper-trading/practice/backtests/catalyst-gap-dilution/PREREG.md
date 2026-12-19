# Pre-registration: catalyst gap-up swing continuation with spread and dilution filters (paper only)
Written Fri 2026-12-18, ~7 PM ET, before any return for this setup was computed. No backtest of this setup was run or read. Paper only; a study, not a rule change. Strategy Tester runs it; Director decides. Swing entries stay paused and swing gates are unchanged.
## 1. Hypothesis and what's new versus #242
**Hypothesis:** catalyst gap-ups (earnings/news) continue over a swing horizon more often when the name is liquid (tight spread) and has no dilution overhang. Removing wide-spread and dilution-flagged names should raise the per-trade edge enough to clear costs.
**#242** (merged; "Catalyst event study: all 6 variants FAIL"): replayed the live **intraday** day-trade setups (ORB, VWAP reclaim/rejection, gap-down shorts; 2R target, flat 15:55) on catalyst days, Jun 2024-Nov 2026. Universe: |gap| >= 3%, prior close >= $5, ADV >= $50M, RVOL >= 2x. Test, SIP: V4 all setups n=1,283, -0.085R at 0.05%/side, -0.179R at 0.10%; V3 ORB -0.029R / -0.078R. It had no spread filter and no dilution filter.
**What changes here:** (a) a **multi-day swing hold** (up to 8 sessions) instead of same-day intraday triggers; (b) **long gap-ups only**, entered at the gap-day close; (c) two new filters #242 did not use: **quoted spread <= 0.3%** and an **EDGAR dilution flag**; (d) **~11 years** of SIP history (2016-2026) instead of 2.5, so the sample can approach the size the power math needs; (e) cost floor **0.10%/side**, an **unfiltered-gap control**, and a sample size fixed before testing.
## 2. Universe and setup (fixed)
- US common stocks and ADRs, incl. inactive/delisted symbols where Alpaca has them (limits survivorship bias). No ETFs, leveraged/inverse funds, warrants, units or rights.
- **Price:** prior close > $5 (same floor as #242 and the $5 penny-stock line, study-2026-12-16).
- **Gap:** open / prior close - 1 >= **+4%** (above #242's 3% news proxy, so the gap is a real event; keeps the sample larger than a 5%+ cut).
- **SIP relative volume:** gap-day SIP volume / mean SIP volume of the prior 20 sessions >= **2.0** (confirms participation; #242 used 2x).
- **Entry:** at the **gap-day close** (MOC), only if the close is still >= 2% above the prior close (the gap held; avoids the first-15-min spreads, ~3x midday per study-2026-12-16).
- **Stop:** the gap-day low (a break of the reaction-day low means the catalyst failed). Skip if risk (entry - stop) is < 0.5% or > 10% of entry (tiny stops inflate R noise; very wide stops are not swing-sized).
- **Exit:** stop, or the close of the **8th session after entry**, whichever comes first (the swing book's maxHoldTradingDays = 8, scripts/swing-params.json). No profit target, so drift can run.
- 1R = entry - stop. R is net of costs on both sides.
## 3. Filters (fixed cutoffs)
- **Spread:** quoted spread (ask - bid) / mid <= **0.3%**, using the last valid Alpaca SIP NBBO quote at or before 15:59:00 ET on the entry day.
- **Dilution flag:** exclude the trade if any of these hold:
  - an **S-1, S-3, 424B\* or F-3** (incl. /A and ASR) accepted in the **30 days** before entry;
  - **shares outstanding up > 10% over 12 months**: latest dei:EntityCommonStockSharesOutstanding from a filing accepted before entry vs the latest one accepted >= 12 months earlier, split-adjusted.
- Unfiltered control = section 2 only, no spread or dilution filter.
## 4. Point-in-time rule
Every input must be known before the entry (gap-day close). An EDGAR filing counts only if its **acceptance timestamp is before 16:00 ET on the entry day**. Share counts and other fundamentals use only filings accepted before entry. No current-snapshot fields (e.g. #242's float_rh_current).
## 5. Data feed
- **Alpaca historical SIP** (free with the paper keys, since 2016; data-feed-options-2026-12-18.md): daily bars, quotes for the spread, and volume for RVOL.
- **RVOL and spread come from SIP only.** If a period or filter has only IEX data, mark it **NOT TESTABLE**; do not substitute IEX.
- Dilution: **EDGAR** submissions API and full-text search (free), plus XBRL company facts for share counts.
## 6. Published-idea decay
- Bernard & Thomas (1989), "Post-Earnings-Announcement Drift: Delayed Price Response or Risk Premium?", *Journal of Accounting Research* 27: 1-36.
- McLean & Pontiff (2016), "Does Academic Research Destroy Stock Return Predictability?", *Journal of Finance* 71(1): 5-32: returns 26% lower out of sample and 58% lower post-publication.
- Martineau (2022), "Rest in Peace Post-Earnings Announcement Drift", *Critical Finance Review* 11(3-4): 613-646: PEAD gone for large stocks since 2006, and later for microcaps.
- Our whole sample (2016+) is post-publication, so it is the post-publication test. **Report results after the publication dates** (all of 2016-2026, plus each half). **If the post-publication edge is near zero, the idea stops there** (Director's rule).
## 7. Costs and sizing
- **0.10%/side floor** for the verdict; also report 0.05%/side for reference. Stops fill at the stop or the gap-through open, then slippage.
- Sizing **half-Kelly or less**, from deflated estimates. Paper only.
## 8. Pre-registered pass bar (primary variant P0, at 0.10%/side; all must hold)
1. Mean net R > 0, and the day-clustered bootstrap 95% CI lower bound > 0.
2. Both halves, **2016-01-04..2020-12-31** and **2021-01-01..latest**, have mean net return per trade minus SPY's return over the same entry-to-exit window > 0.
3. **Sample size first:** before any return is computed, count P0 trades and write down the minimum detectable edge, MDE = 1.96 x 1.239 x sqrt(1.13) / sqrt(n). Inputs: SD 1.239R and design effect 1.13 (study-backtest-rigor-2026-12-18.md); +0.05R needs ~2,360 trades iid, ~2,670 day-clustered (same file). If the observed edge is below the MDE, or n is too small, the verdict is FAIL (insufficient sample).
4. **Control:** P0 mean net R > the unfiltered gap set's mean net R, and the filtered-minus-unfiltered difference has a day-clustered 95% CI lower bound > 0.
5. **Any-eligible-day control (Director rule):** P0 mean net R must also beat the same names, with the same entry, stop, exit and costs, entered on random non-gap eligible days (matched count, 1,000 draws). Report the empirical p-value; it must be < 0.05.
Also report DSR against the logged trial count. Any later tweak is a new hypothesis on new or forward data.
## 9. Variant log (3 pre-declared, Director's cap is 6; all reported)
- **P0 (primary):** sections 2-3 as written.
- **P1:** as P0, but the time stop is 20 sessions (longer drift window).
- **P2:** as P0, but earnings gap-ups only (8-K Item 2.02 or earnings calendar known before entry).
Only P0 can pass. A pass on P1 or P2 alone is not a pass. Every variant run, including failures, goes in the log.

## 10. Added Strategy Tester Constraints (Take Priority Over Conflicts)

Committed before pulling any price or quote data for this study:

1. **Windows:**
   - **Dev:** `2016-01-01` to `2020-12-31`.
   - **Test:** `2021-01-01` to `2026-11-30` (tested once, untouched during dev).
   - **Recent sub-window:** `2025-07-01` to `2026-11-30` reported on its own; must be positive.
2. **Post-publication screen FIRST (dev window only):**
   - Run the unfiltered gap control and **P0** on `2016-01-01..2020-12-31` first.
   - If P0 dev expectancy at **0.10%/side** is `<= +0.05R`, OR P0 dev trade count `< 75`, **STOP**. Report as `stopped at post-publication screen` and do **not** touch the `2021-01-01..2026-11-30` test data.
3. **Combined pass bar (standard Strategy Tester bar added to Section 8; neither is loosened):**
   - On Test (`2021-01-01..2026-11-30`) at **0.10%/side**:
     - At least **150 trades**.
     - Expectancy **>= +0.20R**.
     - Day-clustered bootstrap 95% CI lower bound **> 0**.
     - Positive in most quarters (**> 50%** of quarters).
     - Positive in `2025-07-01..2026-11-30`.
     - Plus every criterion in Section 8 (mean net return minus SPY > 0 in both halves, MDE computed before returns, beats unfiltered gap control with day-clustered 95% CI lower bound > 0, beats any-eligible-day control on same names with p < 0.05, DSR reported).
   - Report **0.05%/side** for reference on every variant and control.
4. **Data & point-in-time integrity:**
   - **Alpaca SIP only** (daily bars, SIP NBBO quotes at or before `15:59:00 ET` for spread, SIP volume for RVOL). Any period or filter that only has IEX data is marked **NOT TESTABLE**; never substitute IEX.
   - **EDGAR** submissions JSON and XBRL `dei:EntityCommonStockSharesOutstanding` via SEC API with a proper `User-Agent` under SEC rate limits; acceptance timestamps strictly before `16:00:00 ET` on entry day.
   - Source of every number is recorded in the results report.
