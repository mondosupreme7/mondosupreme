# WCE HH cost screen (ST-39): RESULTS
Dev only. Simulated paper-trading research. No commits, PRs, messages, trading code or gates touched.
Rules: RULES-written-before-results.md, sha256 e14be5c6110aae0f581a8a110bb93427533b0d89743f2f4fefc40d42c22d0fe3 (unchanged, verified after the run).

## Verdict: SKIP. Do not pre-register any variant for 2016+.
The primary V1 (asset-based HH, equal-weight) fails 4 of the 5 bar items:
1. Gross excess per hold is +0.32% vs SPY (needs >= 0.40%) and -0.58% vs the same-date random control. FAIL.
2. V1 sits at the 32.5th percentile of the 200 random draws (needs > 95th). FAIL.
3. Net excess vs SPY at 0.10%/side is +0.16%. PASS.
4. Excess vs SPY is positive in 2 of 5 formation years (needs most). FAIL.
5. Removing the HH cell's top-5 caps turns V1's excess vs SPY to -0.73%. FAIL.
Per rules section 12, no other variant is promoted. V2 (value-weighted) is the best of the six, but it is not a lead: it is at the 84.5th control percentile, it is positive vs SPY in 3 of 5 years, and removing its top-5 caps turns its excess to -0.63%.

## Formations and MDE (recorded in STATUS.md before any portfolio result)
- Asset-based signal coverage by June formation: 2010 39.9%, 2011 61.0%, 2012 66.9%, 2013 67.1%, 2014 68.0%, 2015 69.5%. June 2010 is below the 50% rule, so V1, V2, V5 and V6 have **5 formations** (2011-2015).
- Equity-based coverage: 2010 57.7%, then 85.6-90.4%. V3 and V4 have **6 formations** (2010-2015).
- MDE of the annual IR = 2.80/sqrt(k): **1.25 for k=5** and **1.14 for k=6**. Both are above 0.8, so the screen is **UNDERPOWERED**. At an assumed 6% tracking error, the MDE is about 7.5%/yr (k=5) or 6.9%/yr (k=6).
- The verdict rests on the point estimates and the control percentile, not on significance. Even so, V1 is negative against random stocks, so more power would not plausibly turn it into a pass.

## Coverage and loser bound
- Asset-based coverage is 66.5% of eligible non-financial member-formations over 2011-15 (62.1% over 2010-15). Equity-based coverage is 83.7% over 2010-15. Both are under 90%.
- The main cause is structural, not missing delisted names. About 90 names a year lack a usable COGS or SG&A tag under the pre-registered tag lists, mostly utilities, energy, rails, and some tech and pharma names. XBRL phase-in explains 2010. Prices exist for every eligible member.
- Missing-name loser bound on excess vs SPY, imputing the missing share at the average losing missing name, or at -100%:
  - V1: -9.26% / -37.31%
  - V3: -6.86% / -20.70%
- Names missing the asset signals earned about the same as names with them in most years, so the coverage gap is not obviously one-sided. 2014 is the exception: missing names earned -5.1% vs +11.0% for names with signals.

## Variant table (per 12-month hold, means across formations; returns gross unless marked net)
| Var | Spec | Formations | Names/yr | Gross | SPY | Ex vs SPY | Random ctrl | Ex vs random | Ctrl pct | Turnover/yr | Net ex-SPY 0.05% / 0.10% / 0.15% | Yrs ex-SPY > 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 PRIMARY | asset, EW | 5 | 53.8 | 12.61% | 12.29% | +0.32% | 13.19% | -0.58% | 32.5 | 0.51 | +0.24% / +0.16% / +0.08% | 2/5 |
| V2 | asset, VW | 5 | 53.8 | 16.00% | 12.29% | +3.71% | 13.42% | +2.58% | 84.5 | 0.29 | +3.65% / +3.59% / +3.52% | 3/5 |
| V3 | equity, EW | 6 | 59.5 | 14.34% | 15.31% | -0.98% | 16.78% | -2.44% | 0.5 | 0.64 | -1.06% / -1.15% / -1.23% | 3/6 |
| V4 | equity, VW | 6 | 59.5 | 15.40% | 15.31% | +0.09% | 16.52% | -1.12% | 27.5 | 0.52 | +0.02% / -0.06% / -0.14% | 4/6 |
| V5 | V1 ex univ top-10 caps | 5 | 51.2 | 11.90% | 12.29% | -0.39% | 13.00% | -1.10% | 24.0 | 0.54 | -0.48% / -0.56% / -0.64% | 2/5 |
| V6 | V2 ex univ top-10 caps | 5 | 51.2 | 13.27% | 12.29% | +0.97% | 13.23% | +0.04% | 53.5 | 0.48 | +0.90% / +0.82% / +0.74% | 2/5 |

Turnover is the average one-way turnover at the interim June rebalances. Costs include the initial buy (turnover 1.0) and the final liquidation.

### Per-formation-year excess vs SPY
- V1: 2011 -5.79%, 2012 -3.44%, 2013 +3.69%, 2014 +10.97%, 2015 -3.84%
- V2: 2011 +10.11%, 2012 -14.93%, 2013 +10.58%, 2014 +14.71%, 2015 -1.90%
- V3: 2010 +5.34%, 2011 -6.94%, 2012 -2.76%, 2013 +3.10%, 2014 +2.62%, 2015 -7.22%
- V4: 2010 +0.68%, 2011 +7.56%, 2012 -15.33%, 2013 +10.06%, 2014 +3.82%, 2015 -6.23%
- V5: 2011 -7.47%, 2012 -2.54%, 2013 +3.00%, 2014 +10.77%, 2015 -5.73%
- V6: 2011 -2.19%, 2012 -2.97%, 2013 +4.10%, 2014 +12.03%, 2015 -6.10%

SPY over each hold: 2010 30.41%, 2011 5.31%, 2012 20.51%, 2013 24.40%, 2014 7.24%, 2015 3.99%.

## Concentration (HH cell's own largest market caps)
| Var | Top-5 weight | Top-10 weight | Ex vs SPY without top-5 | Ex vs SPY without top-10 |
|---|---|---|---|---|
| V1 | 9.3% | 18.6% | -0.73% | -0.29% |
| V2 | 52.1% | 69.5% | -0.63% | +1.20% |
| V3 | 8.5% | 17.0% | -1.12% | -1.98% |
| V4 | 44.3% | 60.5% | -0.60% | -3.29% |
| V5 | 9.8% | 19.6% | -0.67% | -0.80% |
| V6 | 41.2% | 59.4% | -0.35% | -0.05% |
The HH cell is led by AAPL, MSFT, AMZN, GOOG, ORCL and INTC. V2's +3.71% vs SPY comes from those mega-caps. Without its top-5 it is -0.63%.

## Report metrics (compounded across the dev formations)
| Var | Total ret | CAGR | Max DD (month-end) | Win rate | Avg win | Avg loss | PF | Trades (name-holds) | Avg hold | B&H SPY total | Worst losing streak (months, peak-to-trough) | Delisted exits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 | 76.68% | 12.06% | -16.83% | 67.7% | 28.33% | -20.48% | 2.89 | 269 | 12 | 76.07% | 3, -16.83% | 4 |
| V2 | 104.79% | 15.41% | -9.88% | 67.7% | 28.33% | -20.48% | 2.89 | 269 | 12 | 76.07% | 3, -9.76% | 4 |
| V3 | 113.16% | 13.44% | -18.36% | 71.4% | 27.39% | -19.79% | 3.46 | 357 | 12 | 129.61% | 4, -18.36% | 7 |
| V4 | 127.21% | 14.66% | -10.34% | 71.4% | 27.39% | -19.79% | 3.46 | 357 | 12 | 129.61% | 4, -8.49% | 7 |
| V5 | 70.52% | 11.26% | -17.75% | 67.2% | 27.85% | -20.47% | 2.79 | 256 | 12 | 76.07% | 3, -17.75% | 4 |
| V6 | 81.85% | 12.71% | -12.93% | 67.2% | 27.85% | -20.47% | 2.79 | 256 | 12 | 76.07% | 3, -12.93% | 4 |
The losing streak is counted on monthly portfolio returns. Win rate, average win/loss and PF are by name-hold, gross.

## Method notes and deviations (data handling only; no rule, bar or window changed)
- Universe: PIT S&P 500 members from /workspace/survfree-data membership intervals, about 500 per June. After excluding SIC 6xxx, about 406-413 eligible non-financial names remain per formation. Large caps only.
- Fundamentals: the local EDGAR companyfacts bulk zip (/workspace/prereg-struct-counts/companyfacts.zip). Only 10-K/10-K/A/10-KT facts filed before each formation were used. The fiscal year is the latest 10-K with its period end 3-18 months before formation. Prior-year values come from the same filing's comparatives.
- Prices: Johnbrick survivorship-free prices.parquet, adj_close, nothing patched from Yahoo. Prices after 2016-06-30 were dropped at load. A name that stops trading inside a hold exits at its last adj_close, and the proceeds sit in cash.
- **Deviation 1, market cap:** the rules define market cap as unadjusted close x XBRL shares. The price file's close is split-adjusted to the 2026 share basis, and XBRL dei share counts have unit errors (x1000, x1e6, or "in millions") plus gaps for about 10% of names. Market cap is therefore CRSP point-in-time |PRC| x SHROUT from the local CRSP slice. It matched clean XBRL-based caps at a median ratio of 1.000. Labels were mapped to PERMNOs by daily-return correlation, with 561 of 591 at 0.99 or higher. COP (corr 0.94) matched cleanly on cap. CCL (corr 0.80) is mapped to a CRSP line with share code 12 and about 214M shares, and its CRSP cap is only 28-60% of the XBRL-based cap, so CCL's cap is likely understated. CCL affects value weights, cap ranking and the NYSE flag only. Eight member-formations have no CRSP cap. They are kept, and for value weights they get the median cap.
- **Deviation 2, NYSE flag:** the SEC submissions exchange field lists many NYSE names as "Nasdaq" (WMT, PEP, HON, CSX, AEP and others). NYSE breakpoints therefore use CRSP point-in-time EXCHCD==1, falling back to the rules' flag when CRSP is missing.
- **Deviation 3, dual classes:** the CIK map gives the same CIK to different issuers: AGN and AGN-201503 (Allergan plc vs Allergan Inc), and JCI and JCI-201609 (Johnson Controls vs Tyco). Their price paths differ. Only true share classes of one issuer were de-duplicated, keeping the larger cap: GOOGL in 2014-15 and WBD (Discovery A) in 2015.
- HH holds about 50-72 names, 14-22% of the signal universe, against 9% expected under independence. Profitability and asset growth are positively correlated, and Nasdaq names clear NYSE breakpoints more often.
- Random control: 200 draws per formation, seed 20261224, same count, same weighting, drawn from the same signal universe. V5 and V6 draw from that universe without its top-10 caps.

## Files
- scratch/extract.py, scratch/signals.py, scratch/mcap_build.py, scratch/returns.py, scratch/portfolio.py, scratch/metrics.py, scratch/extra.py
- scratch/metrics.json holds all metrics. Large intermediates stay in scratch/.
- Rules file note: line 80 was redacted after publication to remove the owner name ("Report metrics"); the rule content is unchanged. Current sha256 01716a7056e11e252512404a52c83f07378e5de2e8014e3068b445a9fe0e2156; original pre-registration sha256 e14be5c6110aae0f581a8a110bb93427533b0d89743f2f4fefc40d42c22d0fe3.
