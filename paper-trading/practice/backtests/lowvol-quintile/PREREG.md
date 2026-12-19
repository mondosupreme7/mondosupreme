# Pre-registration: low-volatility quintile of point-in-time S&P 500 members vs SPY (PAPER-ONLY study)
Written Sat 2026-12-19, ~10:10 AM ET, before any return for this rule was computed or viewed. Only membership, coverage, rebalance counts, quintile sizes and name turnover were computed. A study, not a rule change. Strategy Tester runs it; Director decides. Swing entries stay paused; gates unchanged. **Paper only.**

## 1. Hypothesis and sources
- **Economic reason:** leverage-constrained and benchmark-hugging investors overpay for high-volatility, high-beta stocks, so low-volatility stocks earn similar or higher returns at lower risk. Baker, Bradley & Wurgler (2011), "Benchmarks as Limits to Arbitrage", *FAJ* 67(1); Frazzini & Pedersen (2014), "Betting Against Beta", *JFE* 111(1): 1-25 (US BAB Sharpe 0.78, 1926-2012); Ang, Hodrick, Xing & Zhang (2006), "The Cross-Section of Volatility and Expected Returns", *JF* 61(1); Blitz & van Vliet (2007), "The Volatility Effect", *JPM* 34(1).
- **Post-publication evidence (mixed):** USMV (launched Oct 2011) tracked the Russell 1000 from 2011 to Mar 2020, then trailed it by about 30 points (Apr 2020-Mar 2021) and 25 points (Jan 2023-Jun 2024) in mega-cap-led rallies (Morningstar, 2024-09-25). McLean & Pontiff (2016): published anomalies earn ~58% less after publication. @six7alpha_com (2026-12-15): of 198 anomalies retested on liquid US stocks 2015-2025, 0 stayed significant after correction.
- **Hypothesis:** an equal-weight portfolio of the lowest-volatility quintile of point-in-time S&P 500 members, rebalanced monthly, keeps pace with SPY (CAGR within 1 point) with a higher Sharpe ratio and a smaller max drawdown, after 0.10%/side costs.
- **Post-publication window:** everything from 2016 is after BBW (2011) and FP (2014), so the whole 2016+ sample is out of sample. **Stop if the edge is near zero:** if P0's Sharpe is not above SPY's, or its CAGR trails SPY by more than 1 point a year, in 2016+.

## 2. Universe, data, point-in-time, survivorship
- **Universe:** S&P 500 members on the rebalance date, from fja05680/sp500 historical constituents (includes removed names). Last snapshot 2026-08-18; later dates carry it forward, and no later changes are recorded.
- **Data:** Alpaca SIP daily bars, split-adjusted, 2016-01-04 onward, plus the 143-name delisted backfill in breadth-count/alpaca_missing. Yahoo v8 adjclose for the pre-2016 part of the 252-day lookback and for names missing from SIP. No volume input. Never Robinhood minute bars. Total-return (dividend-adjusted) prices for portfolio returns; SPY adjusted the same way.
- **Survivorship:** share of PIT members with prices: 2005 53%, 2010 65%, 2015 73%, 2016 96%, 2021 98%, 2026 99.5%. Pre-2016 fails the ≥90% rule, so **no pre-2016 dev period**. Names with ≥253 sessions of history at the rebalance: 2016 holding months 74.7% (the lookback reaches into 2015), 2017-2020 96.6%, test 2021-2026-11 98.0%, Jul 2025-Nov 2026 98.6%. **Dev = 2017-2020; test = 2021-01 to 2026-11.** A held name that stops trading exits at its last available close.

## 3. Rule P0 (primary; only P0 can pass)
- On the last trading day of each month (close), rank eligible members by the standard deviation of daily returns over the prior 252 sessions (at least 240 needed).
- Hold the lowest 20% (about 96-100 names), **equal weight**, bought at the **next session's open**. Rebalance monthly back to equal weight. Fully invested; no leverage; no SPY gate.
- Costs charged on traded notional at each rebalance, including the initial buy and drift rebalancing.

## 4. Variants (6 pre-declared, cap 6; log every one, failures too)
- **P0:** section 3. **P1:** inverse-volatility weights (S&P 500 Low Volatility style). **P2:** quarterly rebalance (Mar/Jun/Sep/Dec; 44 rebalances). **P3:** 126-session volatility lookback. **P4:** lowest-beta quintile (252-session beta to SPY), the long leg of BAB. **P5:** lowest-volatility quintile of the top half by 12-1 month return (quality-momentum tilt).

## 5. Costs, sizing, controls
- Verdict at **0.10%/side**; 0.05%/side for reference; 0.15%/side stress. Median one-way monthly name turnover is 7.1% (test), so costs are about 0.2% a year.
- **Sizing:** if adopted, half-Kelly or less from deflated estimates; unlevered. Paper only.
- **Any-eligible-day / random-portfolio control:** at each rebalance draw 100 random eligible members, equal weight, same dates and costs, 1,000 draws. p = share of draws with Sharpe ≥ P0 and share with CAGR ≥ P0; both must be < 0.05. Also compare with SPLV and USMV (Alpaca SIP, available 2016+) as descriptive checks.

## 6. Feasibility counts and MDE (counts only, no returns)
| Period | Monthly holding periods | ≥150? |
|---|---|---|
| 2016-01 to 2026-11 | 131 | no |
| Dev 2017-2020 | 48 | no |
| **Test 2021-01 to 2026-11** | **71** | **no** |
| Jul 2025-Nov 2026 | 17 | no |
- Stock-months in the quintile: 12,625 (2016+), 7,009 (test). They are not independent, so the honest trade unit is the **monthly portfolio period**.
- **FLAG FOR DIRECTOR: the ≥150-trade bar cannot be met** by a monthly portfolio in 2016+ (max 131). Proposed alternative, for Director to accept or reject: ≥60 test months; judge on Sharpe, CAGR and drawdown vs SPY, with block-bootstrap CIs; the 17-month Jul 2025-Nov 2026 window is reported but is weak evidence.
- **MDE (computed first):** SPY monthly SD is 4.32% in the test window (15.0% a year). The power of a Sharpe comparison depends on P0's tracking error vs SPY, which is not computed here because it needs portfolio returns. Strategy Tester computes it before judging: for an information ratio, MDE ≈ 2.8 / sqrt(years). Over 5.9 test years that is about 1.15, so only a very large risk-adjusted edge can be shown statistically. Low power is expected.

## 7. What's new versus failed studies
- **#256 sector momentum, #257 2%-band SPY gate, #271 Dojidad:** trend or momentum timing. This picks stocks by trailing volatility and is always fully invested.
- **#258 RSI(2), #266 rubber band, #268 SetupAlpha, #270 Double 7:** short-term mean-reversion entries. This is a slow, monthly, structural tilt.
- **#259 ORB, #260 catalyst:** day-trade entries. **#269 turn of the month:** a calendar flow with 12 trades a year.
- **#267 Lag 7** failed partly because it was only ~18% invested versus buy-and-hold. P0 is 100% invested, so it is compared with SPY directly.
- Cross-asset trend (candidate c) overlaps #256, the SPY trend studies, #257 and the failed GEM dual-momentum test (survey 2026-12-11). Index rebalancing (candidate a) has faded: Greenwood & Sammon (2022/2024) find the S&P 500 addition effect below 1% and statistically zero in 2010-2020. Also, announcement timestamps are not in our data, and only 33 additions and 33 deletions fall in Jul 2025-Nov 2026.

## 8. Pass bar (P0 only, test 2021-01 to 2026-11, at 0.10%/side; all must hold)
1. **MDE first** (section 6), recorded before returns. Sample: ≥60 test months under the alternative bar, pending Director.
2. **Keeps pace:** CAGR ≥ SPY CAGR − 1.0 point a year. **Risk-adjusted edge:** Sharpe ≥ SPY Sharpe + 0.10. Max drawdown ≤ SPY max drawdown.
3. Most of the 24 test quarters have a positive P0 return, and most have excess return vs SPY ≥ −0.25 point (pace, not necessarily beat).
4. **Jul 2025-Nov 2026:** CAGR ≥ SPY CAGR − 1.0 point a year, on its own.
5. **Both halves** (2017-2021 and 2022-2026-11) meet item 2's CAGR and Sharpe conditions.
6. Beats the random-portfolio control (section 5), p < 0.05 on Sharpe.
7. Block-bootstrap (6-month blocks) 95% CI on the Sharpe difference reported; dev screen: stop if dev 2017-2020 CAGR trails SPY by more than 1 point a year.
8. Report DSR against the logged trial count plus the 6 variants. Any later tweak is a new hypothesis.

## Addendum A — Director approval and tightenings (Sat 2026-12-19, ~10:15 AM ET, before any return was computed)
Director approved the portfolio bar (≥60 test months, section 8) with these binding changes. Where they conflict with sections 2-8, this addendum wins.
1. **Dev = 2016-01 to 2020-12, screened first.** Test (2021-01 to 2026-11) runs only if dev passes: dev CAGR ≥ SPY − 1.0 pt/yr AND dev Sharpe ≥ SPY Sharpe, at 0.10%/side. In 2016 the 252-session lookback uses Yahoo v8 adjclose for the 2015 part (section 2), and members with fewer than 240 sessions are ineligible that month. The ineligible share is reported. "Both halves" (section 8.5) = 2021-01 to 2023-12 and 2024-01 to 2026-11.
2. **Survivorship:** PIT membership includes delisted names. Coverage = the share of member-months with a price, reported per year. If any dev or test year is under 90%, report the result with every unpriced member held at quintile weight, earning that month's worst eligible-member return (loser bound). The verdict uses the bound for that year.
3. **Fixed parameters for P0:** 252-session daily-return SD (≥240 required). Rank at the close on the last trading day of the month; trade at the next session's open. Exactly 6 variants (P0-P5, section 4); no others.
4. **Beats random:** P0's Sharpe AND CAGR must each be above the 95th percentile of 1,000 random equal-weight portfolios. Each random portfolio holds the same number of names as P0's quintile that month, drawn from the same eligible members, with the same dates and costs. This replaces the fixed 100-name draw in section 5.
5. **Costs:** 0.10%/side on every rebalance trade's notional, including the initial buy, monthly rebalances back to equal weight, and exits from names that stopped trading. 0.05%/0.15% are reference and stress only.
6. **Outcome:** a pass sends it to the forward-test list only, with no live or paper entries. Swing entries stay paused and the gates are unchanged.

## Addendum B — clarifications requested by Strategy Tester (Sat 2026-12-19, ~10:20 AM ET, still before any return was computed)
1. **Variants:** P2 (quarterly rebalance) and P3 (126-session lookback) are **dropped** because they conflict with A.3's fixed lookback and rebalance day. The final set is **4 variants: P0, P1 (inverse-vol weights), P4 (lowest-beta quintile, 252-session beta), P5 (low-vol within the top half by 12-1 month return)**. All use 252 sessions and month-end rebalancing. DSR counts these 4 plus the logged trial history.
2. **Lookback loser bound (2016 months, and any month under 90%):** eligible share = members with ≥240 sessions of history ÷ all PIT members that month. Where it is below 90% (2016: 74.7%), the verdict uses a bound: assume 20% of the ineligible members would have been in the quintile, add them at equal weight alongside P0's names, and give each that month's worst return among eligible members. Report P0 both raw and bounded. Dev passes only if the **bounded** result meets A.1.
3. **Random control (restated):** P0 passes only if its Sharpe and its CAGR are each above the 95th percentile of 1,000 equal-weight random portfolios. Each random portfolio holds the same number of names as P0 that month, drawn from the same eligible members, on the same dates, with the same costs.
4. **Verdict cost floor:** 0.10%/side on all turnover (A.5). 0.05% and 0.15% are reference and stress only and never decide a pass.
