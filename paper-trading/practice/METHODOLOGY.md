# Backtest Methodology Reference

Practical statistical rigor reference for simulated paper-trading research (`paper-trading/practice/`). Designed specifically for daily-bar small-cap (non-S&P 500) event and cross-sectional studies where round-trip trading costs average 1.0–1.6% and holding horizons span 5–60 trading days.

All companion tools live in `paper-trading/practice/backtests/_tools/` (`dsr.py`, `pbo.py`, `calendar_time.py`), with cumulative trials recorded in `paper-trading/practice/TRIAL-LOG.csv`.

---

## 1. Why This Reference Exists: The Dev-Pass / Test-Fail Failure Mode

Two consecutive event-drift studies cleared our 2016–2020 dev screens and then lost 3–6% per trade on the untouched 2021–2026 test window:

| Study (V1 Primary) | Dev 2016–2020 Net ($10k 1x) | Dev Excess vs Random (Gross / Net) | Dev Median / Trim10 Excess vs EW | Dev Day-Clustered LB95 | Dev Non-Overlap Block LB95 | Dev Implied Excess SR (Ann.) | Test 2021–2026 Net |
|---|---:|---:|---:|---:|---:|---:|---:|
| `sc-gap-pead-1231` (60d hold, 21 blocks) | +4.35% | +2.52% / +0.96% | **−1.04% / −0.01%** | +2.20% | +1.39% | +0.26 | **−3.65%** |
| `sc-ftd-squeeze-0101` (40d hold, 31 blocks) | +3.21% | +2.55% / +1.18% | **−0.77% / −0.02%** | +0.07% | **−0.08%** | +0.23 | **−6.10%** |

Reconstructing our trial history in `TRIAL-LOG.csv` (148 logged entries: 24 small-cap dev harness trials + 278 small-cap Scout pre-screen cells = **302 small-cap trials**, 456 trials repo-wide; cross-trial dev Sharpe variance $V[\widehat{SR}_{\text{ann}}] = 0.643$) shows what happened using **dev-period numbers only**:

1. **Unmeasured selection bias:** Across $N = 302$ small-cap trials (or even $N_{\text{eff}} \approx 151$ at 50% correlation), the expected maximum annualized Sharpe under zero skill is $SR_0 = 2.14\text{–}2.32$. Both dev passes had implied excess Sharpe $\approx 0.23\text{–}0.26$, giving a **Deflated Sharpe Ratio (DSR) of 0.000** (and even on *total* net return ignoring the control, DSR was 0.007 for `sc-gap-pead-1231` and 0.000 for `sc-ftd-squeeze-0101`, vs the 0.95 bar).
2. **Overlapping-hold inflation:** Day-clustered LB95 treats 115–749 signal dates as independent, even when 40–60d holding windows overlap by 95%+. On `sc-ftd-squeeze-0101`, non-overlapping block LB95 was already negative (−0.08%) on dev.
3. **Right-tail & 2020 concentration:** Both studies had *negative* median excess and near-zero 10%-trimmed excess vs the equal-weight universe on dev. On `sc-gap-pead-1231`, 2020 alone averaged +11.93% net vs +2.07% in 2016–2019.

---

## 2. Multiple Testing & Selection Bias

When a team runs up to 3 studies/day ($\le 6$ variants each) plus Scout pre-screens (often 16–30 cells per idea), classical $p < 0.05$ ($t > 1.96$) guarantees false discoveries.

### Core Methods & When to Use Them

| Method | Paper | What It Controls | When to Use Here |
|---|---|---|---|
| **$t > 3.0$ hurdle** | Harvey, Liu & Zhu (2016) *RFS* | Family-wise error rate (FWER) across hundreds of published/tested factors | Baseline sanity floor for any single strategy excess-return t-stat |
| **Haircut Sharpe (Bonferroni / Holm / BHY)** | Harvey & Liu (2015) *JPM* | Penalizes observed Sharpe by converting to a multiple-testing-adjusted p-value | Quick dev-screen haircut via `_tools/dsr.py:haircut_sharpe_bonferroni` & `haircut_sharpe_bh` |
| **White's Reality Check (RC)** | White (2000) *Econometrica* | Tests $H_0: \max_k E[f_k] \le 0$ via stationary bootstrap | Comparing $N$ strategies against a benchmark; loses power if many awful models are included |
| **Hansen's SPA Test** | Hansen (2005) *JBES* | Studentized RC with sample-dependent null (drops clearly inferior models) | Preferred over RC when testing a noisy grid of variants |
| **Romano–Wolf StepM** | Romano & Wolf (2005) *Econometrica* | Stepdown FWER control preserving cross-strategy dependence via block bootstrap | Identifying *all* genuine winners in a correlated family without Bonferroni's independence assumption |
| **BH / BY FDR** | Benjamini & Hochberg (1995) *JRSS-B*; Benjamini & Yekutieli (2001) *Ann. Stat.* | Controls False Discovery Rate (expected share of false positives among discoveries) | Screening Scout's candidate pool; use **BY** (adds $\sum_{i=1}^m 1/i$ factor) when variants are correlated |

**Common Trap:** Counting only the 6 pre-registered variants in `study.py` while ignoring the 30–300 cells Scout screened beforehand. Every pre-screened cell that influenced which idea reached pre-registration **must** be logged in `TRIAL-LOG.csv` and counted in $N$.

---

## 3. Bailey & López de Prado Toolkit (`dsr.py`, `pbo.py`)

### 3.1 Probabilistic & Deflated Sharpe Ratio (`_tools/dsr.py`)

**Probabilistic Sharpe Ratio (PSR; Bailey & López de Prado 2012):** Probability that the true Sharpe exceeds benchmark $SR^*$, correcting for sample length $T$, skewness $\hat{\gamma}_3$, and raw (Pearson) kurtosis $\hat{\gamma}_4$ (normal $= 3$):

$$\widehat{PSR}(SR^*) = \Phi\!\left(\frac{(\widehat{SR} - SR^*)\sqrt{T - 1}}{\sqrt{1 - \hat{\gamma}_3 \widehat{SR} + \frac{\hat{\gamma}_4 - 1}{4}\widehat{SR}^2}}\right)$$

All $SR$ inputs inside PSR are **non-annualized** (per-observation). Passing annualized $SR$ without scaling by $1/\sqrt{\text{periods/yr}}$ overstates $z$ by $\sqrt{\text{periods/yr}}$.

**Deflated Sharpe Ratio (DSR; Bailey & López de Prado 2014):** Sets $SR^* = SR_0$, the expected maximum Sharpe across $N$ independent trials with cross-trial Sharpe variance $V[\{\widehat{SR}_n\}]$ (False Strategy Theorem):

$$SR_0 \approx \sqrt{V[\{\widehat{SR}_n\}]}\left((1 - \gamma)\Phi^{-1}\!\left(1 - \frac{1}{N}\right) + \gamma\Phi^{-1}\!\left(1 - \frac{1}{Ne}\right)\right), \quad \gamma \approx 0.5772$$

**Worked Benchmark (verified in `test_dsr.py`):** Bailey & López de Prado (2014) example: $SR_{\text{ann}} = 2.5$, $T = 1250$ (5 yr $\times$ 250d), $N = 100$, $V[SR_{\text{ann}}] = 0.5$, $\hat\gamma_3 = -3$, $\hat\gamma_4 = 10 \Rightarrow SR_0 = 0.1132$/day ($1.790$ ann.), $\text{DSR} = 0.9004$ (fails 0.95 bar; passes at $N = 46$ with $\text{DSR} = 0.9505$).

**Effective Number of Independent Trials ($N_{\text{eff}}$):** Parameter sweeps produce correlated return series. `effective_n_trials()` provides three estimators from a $T \times N$ trial-returns matrix:
- `participation_ratio` (default): $N_{\text{eff}} = N^2 / \sum \lambda_i^2$ from correlation eigenvalues ($= N$ if orthogonal, $= 1$ if identical).
- `avg_corr`: $N / (1 + (N-1)\max(\bar\rho, 0))$.
- `cluster`: Ward hierarchical clustering on distance $\sqrt{(1-\rho)/2}$ choosing $K$ by peak silhouette score.

*Rule of thumb:* Report DSR at both $N_{\text{eff}}$ and raw $N$ (conservative upper bound). Never estimate $V[\{SR_n\}]$ from only the top survivors—include failed and skipped trials from `TRIAL-LOG.csv`.

**MinTRL & MinBTL:** `min_track_record_length()` gives the minimum observations $T$ needed for PSR $\ge 0.95$; `min_backtest_length()` (Bailey et al. 2014) shows that with 5 years of dev data (2016–2020), searching more than ~45 independent zero-skill trials guarantees a spurious annualized Sharpe $\ge 1.0$.

### 3.2 Probability of Backtest Overfitting via CSCV (`_tools/pbo.py`)

**CSCV (Bailey, Borwein, López de Prado & Zhu 2017 *JCF*):** Given a $T \times N$ matrix $M$ of calendar-time returns across $N$ variants:
1. Partition $T$ into $S$ even chronological blocks (default $S = 16$, giving $\binom{16}{8} = 12,870$ splits; use $S = 8\text{–}10$ if $T < 160$).
2. For each split $c$ into training $J$ ($S/2$ blocks) and test $\bar{J}$ ($S/2$ blocks), pick the IS winner $n^* = \arg\max_n R_J(n)$.
3. Compute its OOS relative rank $\bar\omega_c = \text{rank}_{\bar J}(n^*) / (N + 1)$ and logit $\lambda_c = \ln(\bar\omega_c / (1 - \bar\omega_c))$.
4. $\text{PBO} = P(\lambda_c \le 0)$ — the probability that the IS-optimal variant performs at or below the OOS median.

**Interpretation:** Pure noise yields expected $\text{PBO} \approx 0.50$; regime-overfit variants yield $\text{PBO} > 0.65$ with a negative IS-vs-OOS degradation slope; genuine persistent signals yield $\text{PBO} < 0.20$ and low `prob_oos_loss`.

**Common Trap:** Running CSCV on overlapping multi-week return rows without block-level alignment leaks serial correlation across adjacent block boundaries. Ensure block length $\gg$ holding period $H$ (e.g., $\ge 60$ trading days per block for 20d holds).

---

## 4. Replication, Post-Publication Decay & Free Benchmarks

- **McLean & Pontiff (2016) *JF*:** Across 97 published anomalies, returns decline **~26% out-of-sample** (data-mining bias) and **~58% post-publication** (arbitrageurs trading away the edge). Decay is faster for liquid, low-cost signals; what survives in small caps is often trapped behind trading costs.
- **Hou, Xue & Zhang (2020) *RFS* ("Replicating Anomalies"):** Of 452 published anomalies, **65% fail** to clear $|t| \ge 1.96$ once microcaps (bottom 20% of NYSE market cap, ~60% of stocks but ~3% of market cap) are mitigated via NYSE breakpoints and value-weighting; **82% fail** at $|t| \ge 2.78$. Equal-weighted small-cap backtests routinely manufacture paper alpha from illiquid microcaps.
- **Jensen, Kelly & Pedersen (2023) *JF* ("Is There a Replication Crisis in Finance?"):** Using empirical-Bayes hierarchical shrinkage across 153 factors in 93 countries, most factor themes replicate qualitatively *gross* of costs when correlation and shrinkage are modeled, but realized alphas shrink dramatically toward zero after small-cap execution costs and post-publication crowding.
- **Chen & Zimmermann (2022) *CFR* — Open Source Asset Pricing (Free Dataset):** Hosted free on Hugging Face (`OpenSourceAP/CrossSection`, Oct 2026 release covering through Dec 2025, 200+ predictors with monthly long-short and decile returns). **How we use it:** Before writing a small-cap study for any published anomaly, check its post-publication monthly return in OSAP; if the gross OSAP return is already near zero or decaying post-2015, skip the study immediately without spending a dev run.

---

## 5. Small-Cap & Microstructure Pitfalls

1. **Microcap & Lottery-Ticket Skew:** Small-cap 40–60d returns are strongly right-skewed. A handful of +300% runners can make *mean* excess +2.5% while the *median* trade underperforms the universe by −1.0%. Always check **median** and **10%-trimmed** excess vs the equal-weight universe control.
2. **Delisting Bias (Shumway 1997 *JF*; Shumway & Warther 1999 *JF*):** Omitting delisting returns biases equal-weight small-cap returns upward. Performance-related delistings average **−30%** on NYSE/AMEX and **−55%** on Nasdaq. Our ≥90% delisted coverage bar (or explicit loser bound) is non-negotiable.
3. **Bid-Ask Bounce in Daily Returns:** Closing prices bounce between bid and ask (Roll 1984; Blume & Stambaugh 1983), creating spurious 1–5 day reversal profits in equal-weight daily bars. Never enter at the same close that triggered a reversal signal; enter at next-day open or next-day close with realistic spread deduction.
4. **Corwin–Schultz (2012) *JF* Spread Estimator Limits:** Estimating spreads from daily high/low ratios assumes continuous trading and no overnight jumps. In volatile small caps, overnight gaps, trading halts, and zero-return days cause frequent negative two-day estimates (which get truncated to zero, biasing averages upward) and misestimate true executable spreads on event days (earnings, squeezes, news gaps) when spreads widen 2–5×. Stress-test at **2× modeled cost** and **0.10%/side** minimum.
5. **Transaction Costs of Anomalies:**
   - **Novy-Marx & Velikov (2016) *RFS*:** Anomalies with monthly turnover > 50% rarely survive realistic trading costs; cost mitigation (banding/hysteresis) is essential.
   - **Frazzini, Israel & Moskowitz (2018) *SSRN*:** From $1.7T of live institutional executions across 21 markets, implementation shortfall scales with spread + $\sqrt{\text{order size} / \text{ADV}}$; small-cap capacity is an order of magnitude tighter than large caps.
   - **Chen & Velikov (2023) *JFQA*:** Combining post-publication decay with realistic bid-ask spreads reduces the average expected return of published anomalies to **essentially zero** for naïve implementations.

---

## 6. Overlapping-Hold Event Studies (`calendar_time.py`)

### Why BHAR and Day-Clustered LB95 Overstate Significance

- **Barber & Lyon (1997) *JFE* & Lyon, Barber & Tsai (1999) *JF*:** Long-horizon Buy-and-Hold Abnormal Returns (BHAR) suffer from new-listing bias, rebalancing bias, and severe right-skewness, causing standard t-statistics to reject a true null far too often.
- **Mitchell & Stafford (2000) *JB*:** Corporate/market events cluster in calendar time and share common factor shocks. Even when you cluster standard errors by **signal entry date** (our current day-clustered LB95), two 40-day trades entered on consecutive days share **39 of 40 days** of market exposure. Treating 115 entry dates across 5 years as independent overstates effective $N$ by ~3–4×.
- **Calendar-Time Portfolio + Newey–West HAC (`_tools/calendar_time.py`):**
  1. On every trading day $t$, form an equal-weight portfolio of all currently active event positions, deduct half the round-trip cost on entry and exit, and subtract the same-date control portfolio return.
  2. Test the resulting daily excess-return time series with **Newey–West (1987) HAC standard errors** (Bartlett kernel, automatic bandwidth $L = \lfloor 4(T/100)^{2/9} \rfloor$).
  3. Use `build_calendar_time_from_daily_panel()` whenever daily price bars are available; use `build_calendar_time_from_events()` only as a fallback when only trade-level summaries exist (with `lags >= median_hold`).

---

## 7. Regime & Time-Variation

- **The 2020 Small-Cap Mania Trap:** Between April and December 2020, zero-rate liquidity and retail speculation drove an extreme regime in small-cap momentum, gaps, and short-squeeze names. Any 2016–2020 dev screen that does not check **ex-2020 net excess** risks fitting 2020 noise that mean-reverts sharply in 2021–2026.
- **Walk-Forward vs Single Split vs CPCV:**
  - A **single chronological split** (2016–2020 dev / 2021–2026 test) preserves an untouched final holdout (which we must keep strictly locked!) but gives only one dev regime realization.
  - **Walk-forward** respects time order but still tests only a single historical path.
  - **Combinatorial Purged Cross-Validation (CPCV; López de Prado 2018, *AFML* Ch. 7)** partitions *within the dev window* into $S$ chronological groups, evaluates $\binom{S}{k}$ test-group combinations, **purges** any training observation whose forward holding window $[t_{\text{entry}}, t_{\text{exit}}]$ overlaps a test block, and applies an **embargo** buffer (e.g., 1% of dev length or $\ge H$ days) immediately after each test block. This generates a distribution of dev OOS paths without ever touching 2021+.

---

## 8. Study Gate Decisions

> **Status: Decisions effective for new pre-registrations from Jan 1, 2027 onward.** P2, P4 and P5 are **ADOPTED (Jan 1, 2027, Director)**. P1 and P3 are **REPORT-ONLY (Jan 1, 2027, Director)** pending Director's review around Jan 15, 2027; they must be reported on every dev pass but do not block. Existing gates remain in force.

| # | Dev Gate | Status | Threshold | Tool / Check | Justification |
|---|---|---|---|---|---|
| **P1** | **Dev Deflated Sharpe Ratio (DSR)** on net excess return | **REPORT-ONLY** pending ~Jan 15, 2027 review | Report on every dev pass at BOTH the cumulative trial $N$ from `TRIAL-LOG.csv` (raw $N$ and $N_{\text{eff}}$) AND a per-family/month $N$. Proposed reference threshold (not blocking): $\text{DSR} > 0.95$ | `_tools/dsr.py` | Directly corrects for our 300+ cumulative small-cap trials. Would have blocked both `sc-gap-pead-1231` (DSR=0.000) and `sc-ftd-squeeze-0101` (DSR=0.000) before touching 2021+. |
| **P2** | **Calendar-Time Newey–West Excess Test** | **ADOPTED (Jan 1, 2027, Director)**, minimum form | For holds of 10 trading days or more: calendar-time NW LB95 $> 0$ **AND** non-overlapping block LB95 $> 0$. Report the NW $t$-stat; $t > 3$ is NOT required yet | `_tools/calendar_time.py` | Eliminates overlapping-hold correlation bias that fooled day-clustered LB95 on `sc-ftd-squeeze-0101` (day LB95 +0.07% vs block LB95 −0.08%). Matches HLZ (2016) $t > 3$ bar. |
| **P3** | **CSCV PBO Across Study Variants** | **REPORT-ONLY** pending ~Jan 15, 2027 review | Report CSCV PBO on every dev pass across the study's $\le 6$ variants (using dev calendar-time daily/block excess returns). Proposed reference threshold (not blocking): $\text{PBO} < 0.20$ | `_tools/pbo.py` | Detects parameter-picking overfit across variant grids before pre-registration locks V1. |
| **P4** | **Distributional & Ex-2020 Robustness** | **ADOPTED (Jan 1, 2027, Director)** | On dev: median excess $> 0$, 10%-trimmed excess $> 0$ vs the equal-weight universe / same-date control, and ex-2020 net excess $> 0$ | Existing harness fields (`ew_universe_control`, `by_year`) | Prevents lottery-ticket right tails and 2020 mania from disguising negative typical-trade alpha (both failed dev passes had negative median excess). |
| **P5** | **Mandatory Trial Logging** | **ADOPTED (Jan 1, 2027, Director)** | Every trial and pre-screen cell (Tester and Scout) must be appended to `paper-trading/practice/TRIAL-LOG.csv` | `paper-trading/practice/TRIAL-LOG.csv` | Keeps $N$ and $V[\{SR_n\}]$ honest and auditable; stops silent pre-screen selection bias. |

Record these in the study template (`paper-trading/practice/backtests/_TEMPLATE/PREREG.md` and `RESULTS.md`).

---

## 9. Primary Reading List

1. **Harvey, C. R., Liu, Y., & Zhu, H. (2016).** "...and the Cross-Section of Expected Returns." *Review of Financial Studies*, 29(1), 5–68. https://academic.oup.com/rfs/article/29/1/5/1843824
2. **Harvey, C. R., & Liu, Y. (2015).** "Backtesting." *Journal of Portfolio Management*, 42(1), 13–28. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2345489
3. **White, H. (2000).** "A Reality Check for Data Snooping." *Econometrica*, 68(5), 1097–1126. https://doi.org/10.1111/1468-0262.00152
4. **Hansen, P. R. (2005).** "A Test for Superior Predictive Ability." *Journal of Business & Economic Statistics*, 23(4), 365–380. https://doi.org/10.1198/073500105000000063
5. **Romano, J. P., & Wolf, M. (2005).** "Stepwise Multiple Testing as Formalized Data Snooping." *Econometrica*, 73(4), 1237–1282. https://doi.org/10.1111/j.1468-0262.2005.00615.x
6. **Benjamini, Y., & Hochberg, Y. (1995).** "Controlling the False Discovery Rate." *JRSS-B*, 57(1), 289–300. https://doi.org/10.1111/j.2517-6161.1995.tb02031.x ; **Benjamini, Y., & Yekutieli, D. (2001).** *Annals of Statistics*, 29(4), 1165–1188. https://doi.org/10.1214/aos/1013699998
7. **Bailey, D. H., & López de Prado, M. (2012).** "The Sharpe Ratio Efficient Frontier." *Journal of Risk*, 15(2), 3–44. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1821643
8. **Bailey, D. H., & López de Prado, M. (2014).** "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality." *Journal of Portfolio Management*, 40(5), 94–107. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551
9. **Bailey, D. H., Borwein, J. M., López de Prado, M., & Zhu, Q. J. (2014).** "Pseudo-Mathematics and Financial Charlatanism." *Notices of the AMS*, 61(5), 458–471. https://doi.org/10.1090/noti1105
10. **Bailey, D. H., Borwein, J. M., López de Prado, M., & Zhu, Q. J. (2017).** "The Probability of Backtest Overfitting." *Journal of Computational Finance*, 20(4), 39–69. https://scholarworks.wmich.edu/math_pubs/42/
11. **López de Prado, M. (2018).** *Advances in Financial Machine Learning* (Ch. 7: Cross-Validation in Finance — Purging, Embargo, CPCV). Wiley. https://www.wiley.com/en-us/Advances+in+Financial+Machine+Learning-p-9781119482086
12. **McLean, R. D., & Pontiff, J. (2016).** "Does Academic Research Destroy Stock Return Predictability?" *Journal of Finance*, 71(1), 5–32. https://doi.org/10.1111/jofi.12365
13. **Hou, K., Xue, C., & Zhang, L. (2020).** "Replicating Anomalies." *Review of Financial Studies*, 33(5), 2019–2133. https://econpapers.repec.org/RePEc:oup:rfinst:v:33:y:2020:i:5:p:2019-2133.
14. **Chen, A. Y., & Zimmermann, T. (2022).** "Open Source Cross-Sectional Asset Pricing." *Critical Finance Review*, 11(2), 207–264. https://www.emerald.com/cfr/article/11/02/207/1324917/Open-Source-Cross-Sectional-Asset-Pricing ; Dataset: https://github.com/OpenSourceAP/CrossSection
15. **Jensen, T. I., Kelly, B., & Pedersen, L. H. (2023).** "Is There a Replication Crisis in Finance?" *Journal of Finance*, 78(5), 2465–2518. https://doi.org/10.1111/jofi.13249
16. **Shumway, T. (1997).** "The Delisting Bias in CRSP Data." *Journal of Finance*, 52(1), 327–340. https://doi.org/10.1111/j.1540-6261.1997.tb03818.x ; **Shumway, T., & Warther, V. A. (1999).** "The Delisting Bias in CRSP's Nasdaq Data." *Journal of Finance*, 54(6), 2361–2379. https://dx.doi.org/10.1111/0022-1082.00192
17. **Corwin, S. A., & Schultz, P. (2012).** "A Simple Way to Estimate Bid-Ask Spreads from Daily High and Low Prices." *Journal of Finance*, 67(2), 719–760. https://doi.org/10.1111/j.1540-6261.2012.01729.x
18. **Novy-Marx, R., & Velikov, M. (2016).** "A Taxonomy of Anomalies and Their Trading Costs." *Review of Financial Studies*, 29(1), 104–147. https://econpapers.repec.org/RePEc:oup:rfinst:v:29:y:2016:i:1:p:104-147.
19. **Frazzini, A., Israel, R., & Moskowitz, T. J. (2018).** "Trading Costs." *SSRN Working Paper 3229719*. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3229719
20. **Chen, A. Y., & Velikov, M. (2023).** "Zeroing In on the Expected Returns of Anomalies." *Journal of Financial and Quantitative Analysis*, 58(3), 968–1008. https://doi.org/10.1017/S0022109022000783
21. **Barber, B. M., & Lyon, J. D. (1997).** "Detecting Long-Run Abnormal Stock Returns." *Journal of Financial Economics*, 43(3), 341–372. https://www.sciencedirect.com/science/article/abs/pii/S0304405X96008902
22. **Lyon, J. D., Barber, B. M., & Tsai, C.-L. (1999).** "Improved Methods for Tests of Long-Run Abnormal Stock Returns." *Journal of Finance*, 54(1), 165–201. https://doi.org/10.1111/0022-1082.00101
23. **Mitchell, M. L., & Stafford, E. (2000).** "Managerial Decisions and Long-Term Stock Price Performance." *Journal of Business*, 73(3), 287–329. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=94137
24. **Newey, W. K., & West, K. D. (1987).** "A Simple, Positive Semi-Definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix." *Econometrica*, 55(3), 703–708. https://doi.org/10.2307/1913610
