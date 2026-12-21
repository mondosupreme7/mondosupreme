# Pre-registration: net share issuance screen, cap-weighted point-in-time S&P 500 excluding the top issuance quintile vs SPY (PAPER-ONLY study)
Written Sat 2026-12-19, ~7:45 PM ET, before any return for this rule was computed or viewed. Only coverage, eligible counts, excluded-set sizes, name turnover, signal quantiles and benchmark/dispersion figures were computed. A study, not a rule change. Strategy Tester runs it; Director decides. Swing entries stay paused; gates unchanged. **Paper only.**

## 1. MDE and needed sample (stated first)
- **Unit:** the monthly portfolio return. Dev 2016-01..2020-12 = 60 months; **test 2021-01..2026-11 = 71 months (5.92 years)**; Jul 2025-Nov 2026 = 17 months.
- **Assumptions (no P0 return used):** (a) P0 vs SPY tracking error **TE = 3%/yr**. This is conservative: dropping a random 20% from the equal-weight PIT S&P 500 moves returns by only 0.65%/yr (test), and cap-weighting shrinks the weight of most excluded names. (b) Dispersion of annual excess return across random same-size exclusions ≈ **1.0%/yr**. (c) 80% power, 5% two-sided, factor 2.80.
- **MDE, annual excess return vs SPY** = 2.80 × TE / √years: **test 3.5%/yr** (2.3 at TE 2%, 4.6 at TE 4%); dev 3.8%/yr; Jul 2025-Nov 2026 (1.42 yr) 7.1%/yr. **MDE vs the random control:** 2.80 × 1.0 / √5.92 = **1.15%/yr** in test.
- **Needed sample** for 1%/yr excess vs SPY at TE 3%: (2.80 × 3 / 1)² ≈ **71 years**. So the test can't prove a small edge over SPY statistically. The verdict rests on the economic bar (section 9) and the random control, which has more power. Strategy Tester recomputes TE and MDE from realized P0 returns before judging and reports the block-bootstrap CI.

## 2. Hypothesis, economic reason, sources
- **Hypothesis:** a cap-weighted portfolio of point-in-time S&P 500 members that excludes the 20% with the highest trailing-12-month net share issuance keeps pace with SPY (CAGR ≥ SPY − 1 pt/yr) with Sharpe ≥ SPY, after 0.10%/side, and beats random exclusions of the same size.
- **Economic reason:** managers issue equity when they think it is overvalued and buy back when it is cheap. Investors underreact to that signal (Myers & Majluf 1984; Loughran & Ritter 1995, "The New Issues Puzzle", *JF* 50(1); Ikenberry, Lakonishok & Vermaelen 1995, *JFE* 39). Pontiff & Woodgate (2008), "Share Issuance and Cross-Sectional Returns", *JF* 63(2): issuance predicts returns better than size, value or momentum after 1970. Fama & French (2008), "Dissecting Anomalies", *JF* 63(4): the effect sits in the heaviest issuers and holds in every size group. Daniel & Titman (2006), "Market Reactions to Tangible and Intangible Information", *JF* 61(4).
- **Why long-only exclusion:** we can't short. The heavy-issuer side carries most of the spread, and Fama-French find the negative returns are confined to the most extreme issuers, so dropping them is the tradable part.

## 3. Post-publication check (stop if near zero)
- The whole 2016+ sample is after Pontiff-Woodgate (2008), so it is all out of sample.
- **Evidence after publication is mixed.** McLean & Pontiff (2016, *JF* 71(1)) find published predictors earn ~58% less after publication. A preregistered retest (FidetoLabs, 2026-10-14) of French's net-issuance portfolios, 2008-04..2026-08, found the long-short FF3 alpha kept 94% of its in-sample size (0.61%/month, t 2.54). But the raw spread was weaker (t 1.59), ~40% is explained by RMW/CMA, decade t-stats fell to 1.73 (2010s) and 1.05 (2020s), and the long leg alone is weaker than the spread. Lee, Park & Pearson (2020, *J. Corp. Finance* 62) find long-run returns after repurchase announcements much lower after 2001. The buyback ETF PKW trailed SPY over 10 years (11.84% vs 14.18%/yr, AssetsAnalyzer), though PKW is not cap-weighted like the index.
- **Stop rule:** if dev P0 CAGR < SPY CAGR − 1 pt/yr, or dev Sharpe < SPY Sharpe, at 0.10%/side, stop. No re-cuts.

## 4. Exact rules, all point-in-time (P0, primary; only P0 can pass)
- **Universe:** S&P 500 members on the month-end date, from fja05680/sp500 historical constituents (includes removed names; last snapshot 2026-08-18, carried forward after that).
- **Signal NI, at month-end close d:** S1 = shares outstanding from the latest observation dated within 15 months before d, taken from a filing **accepted before the entry bar** (next session's 9:30 ET open). S0 = the observation dated closest to 12 months before S1's date (allowed window 300-430 days earlier), also accepted before the entry bar. Tag priority: dei:EntityCommonStockSharesOutstanding (summed across share classes), then us-gaap:CommonStockSharesOutstanding (summed across classes), then WeightedAverageNumberOfDilutedSharesOutstanding. Both observations are split-adjusted to d using split ex-dates up to d. **NI = ln(S1 / S0).**
- **Eligible:** a member with a price on d and a valid NI. Members without NI are not held and are counted in coverage.
- **Portfolio:** exclude eligible members with NI ≥ the 80th percentile of eligible NI that month (~97-99 names). Hold the rest (~380-395 names), **weighted by market cap** (split-adjusted close × split-adjusted shares outstanding, both known at d). Fully invested, no leverage, no SPY gate.
- **Entry/rebalance:** trade at the **open of the next session** after d. Reset to target cap weights monthly. A held name that stops trading exits at its last available close, and the proceeds go to the remaining names.
- **Sizing:** if ever adopted, half-Kelly or less from deflated estimates; unlevered. A pass goes to the forward-test list only.

## 5. Costs
Verdict at **0.10%/side** on all traded notional: initial buy, monthly rebalances, exclusions, additions and exits. Name turnover is ~2% of holdings a month (median 1.8% new names), so costs should be well under 0.2%/yr. 0.05% and 0.15% are reference and stress only.

## 6. Control
**Random same-size exclusion:** at each rebalance, exclude the same number of eligible members at random, cap-weight the rest with the same weights, dates and costs; 1,000 draws. P0 passes only if **both** its Sharpe and its CAGR are above the 95th percentile of the draws. Also report the cap-weighted eligible universe (no exclusion) as a descriptive check on the cap-weight construction.

## 7. Variants (6 total including P0; log every one, failures too)
- **P0:** section 4. **P1:** exclude only the top NI decile. **P2:** hold only net repurchasers (NI < 0), cap-weighted. **P3:** P0 rebalanced quarterly (Mar/Jun/Sep/Dec). **P4:** P0 equal-weighted. **P5:** P0 with NI measured over 24 months (S0 dated 660-800 days before S1).
- Only P0 can pass. DSR is reported against these 6 plus the logged trial history.

## 8. Data feed per input
- **Prices and returns:** Alpaca SIP daily bars, adjustment=all (total return) for returns, 2016-01-04 onward, plus the breadth-count/alpaca_missing delisted backfill. Weights use split-adjusted closes (Alpaca SIP adjustment=split, or Yahoo v8 quote close). Yahoo v8 is the fallback for missing names.
- **Shares outstanding:** SEC XBRL companyfacts bulk (free). **Acceptance timestamps:** SEC Financial Statement Data Sets (sub.txt "accepted", free), joined on accession. companyfacts "filed" is only a date, and 9.3% of acceptance dates differ from it. Where no timestamp exists, use filed date + 1 business day (conservative).
- **Splits:** Yahoo v8 chart split events. **Membership:** fja05680/sp500. **SPY:** Alpaca SIP, adjusted the same way.
- No volume or relative-volume input. **Never Robinhood minute bars.**

## 9. Split, coverage, pass bar
- **Dev 2016-01..2020-12, screened first; test 2021-01..2026-11 only if dev passes** (section 3 stop rule). Halves: 2021-01..2023-12 and 2024-01..2026-11, each reported against SPY.
- **Coverage (members with price and NI):** 2016 average 93.8% (minimum 92.7%, Jan 2016); dev minimum 92.7%; test minimum 96.2%; Jul 2025-Nov 2026 minimum 96.2%. Every month is ≥90%, so **no loser bound is needed**. Report coverage per year; if any month falls below 90%, apply the low-vol bounded rule to that month.
- **Portfolio bar (P0, test, 0.10%/side; all must hold):**
  1. MDE first (section 1).
  2. At least 60 test months (71 available).
  3. CAGR ≥ SPY CAGR − 1 pt/yr, and Sharpe ≥ SPY Sharpe.
  4. Above the 95th percentile of the random control on both Sharpe and CAGR.
  5. Most of the 24 test quarters have excess return vs SPY ≥ −0.25 pt.
  6. Jul 2025-Nov 2026: CAGR ≥ SPY − 1 pt/yr, on its own.
  7. Both halves meet item 3.
  8. Report the 6-month block-bootstrap CI on the Sharpe difference and on excess CAGR, plus DSR.
- Any later tweak is a new hypothesis.

## 10. What's new versus earlier failed studies
- **#278 low-vol quintile:** an equal-weight ~100-name selection that started ~2 pts/yr behind cap-weighted SPY. An equal-weight PIT S&P 500 made 12.03% vs SPY 14.13% CAGR over 2016-2026-11. P0 keeps ~80% of the index at cap weights, so it starts close to SPY and only removes a fundamentally weak group.
- **Not a price signal:** it uses corporate financing from EDGAR, not volatility, beta, trend or momentum (#256, #257, #271, cross-asset trend) and not short-term reversal or chart entries (#258, #266, #268, #270, #259, #260, VWAP rejection). It is not a calendar flow (#269) and not index-rebalance flow.
- **Low turnover:** ~2% of names a month, versus monthly quintile reshuffles.

## Addendum A (Sun 2026-12-20, ~7:50 AM ET, before any P0 return was computed): Director's conditions for running
1. **Status: UNDERPOWERED vs SPY.** The 3.5%/yr MDE is well above any plausible issuance edge for a long-only exclusion. **The primary test is the random same-size exclusion control (section 6, MDE 1.15%/yr).** P0 must be above the 95th percentile of the 1,000 draws on both Sharpe and CAGR. The SPY comparisons (section 9 items 3, 5, 6, 7) are a secondary sanity check and are still reported and still required.
2. **Dev stop rule unchanged (section 3):** if dev fails, the study is closed with no re-cuts, no rescue variants, and at most 6 variants in total (P0-P5, section 7).
3. **Net of costs:** P0's excess return over the random-control median must be positive at 0.10%/side after all turnover (about 2% of names a month), in dev and in test.
4. **Commit before results:** this file goes into the study PR as `PREREG.md`, unedited and in the first commit, with the `needs-director` label, before any results are committed.

## Addendum B (Sun 2026-12-20, ~10:10 AM ET, before any P0 return was computed): data-handling answers agreed with Strategy Tester
1. **Cap weights:** use split-adjusted closes only if shares outstanding get the same split factors. Otherwise, weight = raw close × as-reported shares, both known at d.
2. **Shares:** sum across share classes. The fallback tag is **basic** weighted-average shares (us-gaap:WeightedAverageNumberOfSharesOutstandingBasic), **not** diluted; this replaces the diluted fallback in section 4. **Same-source rule:** S0 and S1 must come from the same tag. If they don't, NI is missing for that name and month, and the name counts against coverage. Coverage figures in section 9 were counted under the old rule, so Strategy Tester recounts them. The section 9 rule still applies: any month under 90% uses the low-vol bounded rule.
3. **Acceptance timestamps:** fill 2026 (and any other missing) timestamps from the EDGAR filing index. Use filed date + 1 business day only where the index has none.
4. **TE/MDE:** recompute from realized dev P0 returns before judging (sections 1 and 8).

## Addendum C (Sun 2026-12-20, ~7:00 PM ET, before any P0 return was computed): random-control reproducibility (requested by Director via Strategy Tester)
1. **Draws:** 1,000, the same count as the low-vol study and section 6. Unchanged.
2. **Generator:** one `numpy.random.default_rng(20261226)` for the whole run, never re-seeded or re-created per month, variant or draw.
3. **Order:** draws are made in month order. For each rebalance month, in calendar order from the first dev month to the last test month, generate the exclusions for draws 1..1,000 in sequence, each as `rng.choice(eligible, size=k, replace=False)`. Here `eligible` is that month's eligible members sorted by ticker, and `k` is the number P0 excludes that month. Dev and test use the same continuous stream.
4. **Reuse:** the same draw paths serve as the control for every variant that needs one, and the draws are saved, with month, draw id and excluded tickers, as an artifact in the study PR. The bar, the stop and the variants are unchanged.

## Addendum D (Mon 2026-12-21, ~10:20 AM ET, before any P0 return was computed): pipeline clarifications agreed with Strategy Tester (items 1–3 confirmed by Director)
None of these changes the pass bar, the stop or the variants. They spell out how existing rules are computed.
1. **Dev stop:** dev passes only if all three hold at 0.10%/side: CAGR ≥ SPY − 1 pt/yr, Sharpe ≥ SPY Sharpe (section 3), and net excess return over the random-control median > 0 (Addendum A.3). The 95th-percentile random-control test (section 9 item 4) applies to the test window only.
2. **Bounded rule (any month under 90% coverage):** add 20% of that month's ineligible members as phantom holdings at P0's average held weight. Each earns the worst eligible member's return that month minus a 0.20% round-trip cost. Apply the same phantom holdings to every random draw that month. Report the number of months the rule touched, in dev and in test.
3. **Sharpe:** excess over 3-month T-bills, for P0, the variants, SPY and the random draws.
4. **Cutoff ties:** the 80th percentile is computed with linear interpolation (numpy default), and every eligible name with NI at or above it is excluded.
5. **Names that stop trading:** exit at the last available close, and the proceeds go pro rata to the remaining holdings at their drifted weights until the next rebalance.
6. **P3:** rebalances only at the Mar/Jun/Sep/Dec month-ends and uses the Addendum C draw paths from those same months.
7. **Draw artifact:** the Addendum C draw paths stay out of git, with their SHA-256 committed in the study PR.

## Addendum E (Mon 2026-12-21, ~11:25 AM ET, before any P0 return was computed): windows are counted by rebalance month (coverage-only question from Strategy Tester)
1. **Windows are labeled by rebalance date.** Each rebalance's month-end holds until the next month-end. Dev = rebalances 2016-01-29..2020-12-31, so returns run Feb 2016–Jan 2021. Test = rebalances 2021-01-29..2026-10-30, so returns run Feb 2021–Nov 2026: 70 complete holding months, still at or above the 60-month minimum. The 2026-11-30 rebalance has no complete holding month before the run, so it isn't scored. Halves: rebalances 2021-01..2023-12 and 2024-01..2026-10. Recent window: rebalances 2025-06..2026-10, so holdings run Jul 2025–Nov 2026. SPY is measured over exactly the same holding dates.
2. **The 2015-12-31 rebalance (71.9% coverage, no pre-2016 SIP data for delisted names) is not in any window and isn't held.** That matches section 9's "dev minimum 92.7% (Jan 2016)", which is the 2016-01-29 rebalance, and section 8's price start of 2016-01-04.
3. **Recounted coverage under Addendum B (Strategy Tester, Dec 21):** dev minimum 93.5%, test minimum 96.4%. Every scored month is at or above 90%, so the bounded rule touches no month (report 0). FRC and SBNY have no SEC share data and count as missing.
The bar, the stop and the variants are unchanged.
