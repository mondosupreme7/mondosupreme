# PREREG A: Time-series trend-following across 16 liquid futures, volatility-targeted (LOCKED)
Status: FINAL and LOCKED before any strategy return was computed. Planning and data QA only so far. No strategy return, signal P&L or test-window performance has been computed or viewed. Paper / simulated research only. This is a study, not a rule change; any live rule change needs approval through Director.
Queue: the only queued futures study. It runs behind the net issuance study and Stock Trader's structural-thesis study, one active study at a time.
Locked: Tue 2026-12-22 (ET), before the study becomes active. Any later change must be a dated addendum approved by Director, written before the affected results are seen.

## 1. MDE (stated first)
- **Unit:** Sharpe ratio of monthly portfolio excess return over cash, tested against 0. Factor 2.80 = 80% power, 5% two-sided.
- **Dev window:** 2001-01..2015-12 = 15.0 years (Director-approved extension from 2005-15). 3,805 trading days.
- **Inputs:** asset volatility and correlation only. 16-market inverse-vol buy-and-hold basket, raw closes, daily returns winsorized at 1%/99% for the volatility estimate, no signal, no strategy return.
- **Dev basket:** volatility 6.68%/yr; average pairwise correlation 0.13; effective independent bets 7.40.
- **Dev MDE Sharpe** = 2.80 / sqrt(15) = **0.72** (0.64 one-sided). About 4.8%/yr at basket volatility.
- **Flag:** NOT underpowered (0.72 <= 0.8). For comparison, the old 2005-15 dev gave 0.84, UNDERPOWERED.
- **Other windows (length only):** test 2016-01..2026-11 (10.9 years) MDE 0.85. Jul 2025-Nov 2026 (1.42 years) MDE 2.35, so the recent check can only test the sign.

## 2. Hypothesis
A diversified, volatility-targeted time-series momentum portfolio across equity index, rates, energy, metals, agriculture and FX futures earns a positive net Sharpe after costs, including roll costs. Evidence: Moskowitz, Ooi & Pedersen (2012), JFE 104(2); Hurst, Ooi & Pedersen (2017), JPM. Post-publication risk: the edge may have weakened since 2012; the dev screen checks this on dev data only.

## 3. Windows
- **Dev:** 2001-01-01..2015-12-31.
- **Test (holdout, untouched until the single test run):** 2016-01-01..2026-11-30.
- **Recent check:** Jul 2025-Nov 2026 must be positive on its own (sign only).
- The 2016+ holdout stays untouched during development. Code refuses dates >= 2016-01-01 unless `--test` is passed, and `--test` is used once.

## 4. Data
- **Source:** Yahoo v8 chart API by direct HTTP, daily, symbols ending in =F. Never yfinance. Alpaca has no futures.
- **Coverage (from the earlier planning pass):** all markets run from 2000-09 (YM from 2002-04) to 2026-12-17. Missing days against the ^GSPC calendar are at most 0.43% in dev and at most 0.15% in 2016-26.
- **The =F series are raw front-month splices with roll jumps, not back-adjusted.**
- **Bad prints:** drop an isolated close whose move is > 8% and reverses by > 8% the next session (e.g. 6J=F 2001-12-17). Applied identically in dev and test.
- **Universe (16):** ES, NQ, YM, ZN, ZB, CL, NG, GC, SI, HG, ZC, ZS, ZW, 6E, 6J, 6B.
- **Excluded:**
  - RTY: starts 2017-07-10, no dev history.
  - PL: missing 20% of dev days.
  - ZT: quarter-start jumps against SHY and thin history quality; duplicate of the rates exposure.
  - **ZF: excluded (decision).** Yahoo ZF=F does not splice on the exchange Treasury roll. Its volume collapses in delivery months (median about 11,000 vs about 416,000 otherwise) and switches on the first session after quarter end. Its delivery-month beta to ZN falls to 0.34-0.52 from 2009, so the series is not a clean front-month 5-year note. It also duplicates ZN (correlation about 0.92), so dropping it barely changes diversification. The roll QA on ZF (98.3% identified) is not used.

## 5. Roll handling (Director-approved)
**Method: ratio back-adjustment from the exchange roll calendar with gap detection.**
1. **Exchange calendar.** For each contract month, compute the exchange last trading day (LTD):
   - Equity index (ES, NQ, YM): third Friday of Mar/Jun/Sep/Dec.
   - Treasuries (ZN, ZB): 7th business day before the last business day of the delivery month (Mar/Jun/Sep/Dec).
   - FX (6E, 6J, 6B): 2 business days before the third Wednesday of Mar/Jun/Sep/Dec.
   - CL: 3 business days before the 25th of the month before delivery (before the prior business day if the 25th is not a business day); monthly.
   - NG: 3 business days before the first calendar day of the delivery month; monthly.
   - Metals: third-last business day of the delivery month. GC Feb/Apr/Jun/Aug/Dec; SI, HG Mar/May/Jul/Sep/Dec.
   - Grains: business day before the 15th of the delivery month. ZC, ZW Mar/May/Jul/Sep/Dec; ZS Jan/Mar/May/Jul/Aug/Sep/Nov.
2. **Expected splice day** = LTD + offset sessions, a fixed vendor convention set from dev diagnostics only: equity 0; ZN/ZB +1; FX +1; CL +1; NG +1; metals 0; grains 0. Held fixed for test.
3. **Basis** = log futures minus log reference, stitched on returns so a reference change never creates a level jump. The primary reference is forward-filled after its first date; the fallback is used only before the primary exists.
   - Primary / fallback: ES SPY/NQ; NQ ^NDX/ES; YM SPY/ES; ZN IEF/ZB; ZB TLT/ZN; 6E FXE/6B; 6J FXY/6E; 6B FXB/6E; GC GLD/SI; SI SLV/GC; HG GC/SI; CL HO/RB; NG HO/CL; ZC ZW/ZS; ZW ZC/ZS; ZS ZC/ZW.
4. **Persistent jump** at session t: J_t = median(basis[t:t+3]) - median(basis[t-3:t]). Set to 0 if the day's own basis change has the opposite sign or is less than half of |J| (reversal or bad print).
5. **Scale** = 1.4826 x median |J| over sessions within [-130, +40] of the expected day that lie outside all displacement windows. Threshold = max(2.5 x scale, 0.15%).
6. **Identification,** in order:
   - Missing data (fewer than 80% of sessions present in the window) -> not identified.
   - Largest persistent jump in [expected-3, expected+3] at or above threshold -> identified, splice = that day (price gap).
   - Else, for ZN, ZB, ZC, ZS, ZW only: volume switch (median volume of the next 3 sessions > 10 x median of the prior 10) within [expected-4, expected+3] -> identified, splice = session after the switch.
   - Else, if a persistent jump >= max(3 x scale, 0.15%) lies in [-10, +8] but outside the detection window -> not identified (jump displaced from calendar).
   - Else -> identified at the expected splice day; the gap is below detection, so the calendar date is used (calendar).
7. **Back-adjustment:** ratio method. On each identified splice day d, earlier prices are multiplied by the ratio of the new to the old contract level implied by the persistent basis jump J_d (equivalently, the splice-day return uses the adjusted level). Unidentified rolls are adjusted at the expected splice day by the measured persistent change there, and are counted against the gate. Returns within a contract are unchanged.
8. **Gate / STOP:** if more than 10% of rolls cannot be identified, overall or in 2001-04, the study STOPS. Every roll is logged in the study folder (rolls_dev.csv, plus method and reference in rolls_dev_log.csv). The test-window roll log is built only at the single test run, with the same rule and the same 10% gate.
9. **Dev QA result (already run, price data only):** 1,313 rolls over the 16 markets, 2001-01..2015-12. Identified 96.80% overall; 95.68% of 347 rolls in 2001-04. Unidentified 3.20% overall, 4.32% in 2001-04. **Gate passes; no STOP.**
   - **Caveat:** only 37.1% of dev rolls were confirmed by a detected price gap or volume switch (37.5% in 2001-04). The rest are "calendar (gap below detection)". For CL and NG none were confirmed by price, because the HO/RB/CL references roll on their own calendars and the basis is noisy. The gate therefore mostly checks that no large jump sits away from the calendar, not that each roll was seen.
   - **Sensitivity:** sibling references give 95.28% overall and 94.52% in 2001-04. Still passes.

## 6. Rule (primary = A1)
- **Signal:** sign of each market's own trailing 12-month roll-adjusted return, measured at each month-end close.
- **Size per market:** w_i = sign_i x (10% / 16) / sigma_i, with sigma_i the 60-day annualized volatility of daily roll-adjusted returns. Gross exposure capped at 400% of equity.
- **Rebalance:** monthly, at the next day's close. Signals use data through the month-end close only.

## 7. Costs
- Base 0.05% per side on traded notional. Stressed 0.10% (**verdict floor**). Extra line 0.15%.
- Plus 1 tick per side per contract (ES 0.25 pt; ZN 1/64; CL $0.01; GC $0.10; etc.).
- Each roll counts as 2 sides.

## 8. Variants (6 maximum, exactly one primary)
- **A1 (primary):** 12-month sign, monthly.
- A2: 3-month sign.
- A3: average of the 1-, 3- and 12-month signs.
- A4: 12-month sign, weekly rebalance.
- A5: volatility-scaled signal clipped to [-1, 1], in place of the sign.
- A6: A1 with a 10% portfolio-level volatility overlay (63-day estimate).
Only A1 is judged against the pass bar. A2-A6 are reported, not promoted.

## 9. Controls
- Long-only equal-risk basket of the same 16 markets.
- Random-sign control: 1,000 draws with the same volatility targeting.
- 60/40 SPY/IEF.
The primary must beat all three on net Sharpe at 0.05% + 1 tick.

## 10. Pass bar (test 2016-01..2026-11, judged once, primary only)
All must hold:
1. At least 120 monthly rebalances (trade-count equivalent of 150 trades).
2. Net Sharpe at least 0.40 at 0.05% + 1 tick (+0.2R equivalent).
3. Day-clustered 95% lower bound of mean daily excess return above 0.
4. Positive at 0.10% + 1 tick (verdict floor). The 0.15% line is reported.
5. Positive in most calendar quarters.
6. Positive on Jul 2025-Nov 2026 alone.
7. Beats all controls (section 9).
8. Walk-forward: both test halves positive; and ±1-step neighbors (lookback 9 and 15 months, volatility window 40 and 90 days) positive.

## 11. Dev screen
On dev only, stop if the primary net Sharpe is <= 0.10 at 0.10% costs (+0.05R equivalent), or if the roll gate fails. Fewer than 75 monthly rebalances in dev also stops.

## 12. Kill condition and stop date
- **Kill** if the roll data gate fails (> 10% of rolls unidentified, in dev or later in test).
- **Kill** if the dev screen fails.
- **Kill** if the primary fails any pass-bar item on the single test run. No re-tuning on the test window; a failed primary is reported as FAIL.
- **Stop date:** if the study has not run within 30 days of becoming the active study, it goes back to Director.

## 13. Multiple testing
Three futures studies were proposed (A trend, B ES dip-buying, C carry). All three count as trials even though B and C were dropped before running, along with every variant (up to 18). Apply a Bonferroni-style reading: divide the significance level by the number of trials, and report a marginal pass as marginal.

## 14. Reporting
Commit summaries only. Large result files stay gitignored. The study PR stays a draft with needs-director and do-not-merge.

## Amendment 1 (2026-12-23, requested by Director before any returns were computed)
Only 37.1% of dev rolls were confirmed by a price gap or volume switch, so a roll-date sensitivity check is pre-registered. The primary result (A1, at the 0.10% verdict cost floor, in every scored window: dev, test, and Jul 2025–Nov 2026) is repeated twice using calendar-only exchange roll dates shifted −1 trading day and +1 trading day, with no gap detection. If the sign of net Sharpe (and net mean excess return) flips in either shifted run, in any window where the primary passes, the study FAILS. The check counts as part of the pass bar and adds no new trials or variants. Both shifted results are reported next to the primary.

## Amendment 2 (approved by Director 2026-12-24 11:08 AM ET; committed before any real-return run)
Clarifies three open readings of the locked rules and Amendment 1. No window, cost, variant or pass-bar threshold other than those named here changes. Earlier text above is unchanged.
1. **A5 scaling.** A5 replaces the sign with the 12-month roll-adjusted return divided by the 60-day annualized volatility, clipped to [-1, 1]. The 60-day annualized volatility is floored at **5% (0.05) annualized** before dividing, so a near-zero volatility cannot blow up the scaling.
   - **Same floor elsewhere:** study.py also divides by the 60-day annualized volatility in the per-market position sizing of section 6, w_i = signal_i x (10% / 16) / sigma_i, which is used by every variant and by the long-only and random-sign controls. The PREREG defines no floor there, so the same **5% annualized** floor is applied to sigma_i before dividing.
   - **Not floored:** the ±1-step volatility-window neighbors in section 10 item 8 (40-day and 90-day windows) divide by a 40- or 90-day volatility, not the 60-day volatility, and the A6 overlay divides by a 63-day portfolio volatility. Neither is a 60-day division, so no floor is added there.
2. **Random-sign control bar.** "Beats the random-sign control" (section 9 and pass-bar item 7) means the primary's net Sharpe at 0.05% + 1 tick is strictly above the **95th percentile** of the net Sharpe of the 1,000 random-sign draws. The median of the draws is also reported, but the median is not the bar.
3. **Amendment 1 flip.** In a ±1-day shifted run, a flip happens if either the net Sharpe or the net mean excess return is <= 0. A flip in either the −1-day or the +1-day shifted run, in any scored window where the primary passes, makes the study FAIL.
4. **Control standard.** For futures, the 95th-percentile random-sign control stands in for the team's same-date random-stock control standard. No extra control is added.
