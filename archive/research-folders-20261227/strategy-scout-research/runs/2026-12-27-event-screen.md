# Run log — 2026-12-27 Small-Cap Event-Driven Screen

Written Sun Dec 27, 2026, ~10:15 AM ET. Paper-money research only. No trades, no trading-code or gate changes.

## Scope & Frozen Methodology
- **Ideas screened (4):**
  1. **NEW — Russell reconstitution** (June recon adds/drops, R1000→R2000 migrations) — free sources only.
  2. **NEW — Spin-offs** (EDGAR Form 10-12B + EFFECT + Alpaca corporate actions; first 1–10 trading days & post-spin index-selling rebound windows).
  3. **RETEST — Post-earnings drift & reaction** (EDGAR 8-K Item 2.02 acceptance timestamps; next open or close entry, 1–10d holds, split by reaction/gap size).
  4. **RETEST — Forward splits outside the S&P 500** (recount on frozen PIT universe; materially different post-ex-date window since pre-ex-date run-up was already dropped).
  - S&P 400/600 additions skipped (already failed with negative median).
- **Universe:** Frozen point-in-time US common-stock universe in `/workspace/smallcap-universe/` (`spread_panel.parquet` + `bars_episodes.parquet`, split-adjusted via `estimators.py`, 10,661 common episodes, 13,470,239 rows, 2016-01-04 to 2026-12-10). ETFs, warrants, units, ADRs, notes, preferreds, rights excluded. Point-in-time S&P 500 members excluded via `/workspace/survfree-data/fja_intervals.csv`.
- **Eligibility (strictly prior-close inputs):**
  - Primary: prior close >= $5 and prior 20-day median daily dollar volume >= $5M (mean 1,618.8 names/day dev, 1,892.0 test).
  - Sensitivity (no-rescue): prior close >= $5 and prior 20-day median daily dollar volume >= $1M (mean 2,310.5 names/day dev, 2,521.8 test).
- **Costs (frozen `smallcap-costmodel-1226/PREREG.md`, PR #462):**
  - `cost_side = max(0.10%, 1.5 * (prior_cs20 / 2) + 0.10 * prior_sig20 * sqrt(order_$ / prior_adv20_$))`
  - Order sizes reported: $200, $10,000 (primary), $100,000. Round trip = entry side + exit side. Stress A = 1.5x, Stress B = 2.0x.
- **Control:** Same-date equal-weight basket of all eligible non-S&P-500 common stocks (excluding extreme single-day prints `|ret1| > 60%`). Never SPY.
- **Windows & Delisted Coverage Flag (`ADDENDUM-coverage.md`):** Dev = 2016–2020 (2016–2019 tagged **[FLAG <90% delisted coverage]**, 2020 = ok); Test = 2021–2026.
- **Pass bar (ALL required on dev primary $5M):** mean gross excess >= +0.40%, top-1%-trimmed mean excess >= +0.40%, median excess > 0%, net positive after base cost-model costs, >= 150 events in 2016+, dev MDE IR <= 0.8 (`2.80 / sqrt(N_dev_dates)`), long-only viable.

## Summary Result
**Passed: 0. Dropped: 4.** Nothing sent to Strategy Tester.

| # | Idea | Primary $5M n (16+ / dev / test) | Sensitivity $1M n (16+) | Best Dev Gross Excess (mean / trim1% / med) | Avg Cost/Side ($10k) | Dev Net ($10k base) | Test Gross / Net ($10k) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Russell reconstitution (NEW) | N/A (no free PIT 2016+ list) | N/A | N/A | N/A | N/A | N/A | **DROP** (no free PIT data) |
| 2 | Spin-offs: first 1–10d & post-spin rebound (NEW) | 77–81 (32–33 / 44–48) | 89–96 | Day0 o->c +4.501% / -1.228% / +0.424%; Day+20->+5d +0.222% / -0.669% / -0.320% | 0.945%–1.061% | -1.713% to -3.279% (rebound/c->c) | -0.728% / -3.357% (Day+20->+5d) | **DROP** (n<150, trim<0, net<0) |
| 3 | EDGAR 8-K Item 2.02 earnings drift & reaction (RETEST) | 43,723 (18,336 / 25,387) | 56,705 | Top20% EAR c->+10d +0.256% / -0.147% / -0.107%; Bot20% Gap o->+5d +0.489% / +0.121% / +0.405% | 0.644%–0.749% | -0.849% to -1.447% | -0.078% / -1.541% (Bot20% Gap); +0.167% / -1.280% (Top20% EAR) | **DROP** (trim<0.40%, net<0) |
| 4 | Forward splits outside S&P 500, post-ex-date 1–10d (RETEST) | 125 (55 / 70) | 159 | oc_1 -0.235% / -0.479% / -0.156%; oc_5 -1.228% / -1.459% / -0.837% | 0.400%–0.437% | -0.926% to -2.412% | -1.628% to -2.541% / -2.936% to -3.904% | **DROP** (n<150, long negative) |

## Detailed Findings

### 1. Russell Reconstitution (NEW) — DROPPED (no free PIT 2016+ list)
- **Published mechanism sources:**
  - Chang, Hong & Liskovich (2015), *Review of Financial Studies* 28(1):212–246, "Regression Discontinuity and the Price Effects of Stock Market Indexing", https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2288184
  - Dimensional Fund Advisors (May 2025), "Even Migrating Stocks Face Index Reconstitution Costs" (2014–2023 R1000↔R2000 migrations), https://www.dimensional.com/be-en/insights/even-migrating-stocks-face-index-reconstitution-costs
- **Free-data audit:**
  - LSEG / FTSE Russell (`lseg.com/en/ftse-russell/russell-reconstitution`) only hosts recent reconstitution PDFs (2023, 2025, 2026); historical 2016–2022 and 2024 URLs return HTTP 404.
  - iShares retired its historical `asOfDate` `.ajax` holdings endpoint (returns SPA HTML shell) and `latest-holdings.csv?asOfDate=...` ignores `asOfDate` and serves only the current day (Dec 24, 2026).
  - Public GitHub constituent repos (`quanthero/US_Indices_Constituents`, `ikoniaris/Russell2000`) only store recent snapshots, not 2016–2020 PIT add/delete lists.
  - SEC EDGAR N-PORT XML begins in 2019 (missing most of the 2016–2020 dev window), and quarterly N-Q/N-CSR diffs conflate June reconstitution with Q2 corporate actions without rank-day/preliminary-list dates.
- **Decision:** Stopped and dropped per free-data rule.

### 2. Spin-offs (NEW) — DROPPED
- **Published mechanism source:** Cusatis, Miles & Woolridge (1993), *Journal of Financial Economics* 33(3):293–311, "Restructuring through spinoffs: The stock market evidence", https://www.sciencedirect.com/science/article/pii/0304405X9390009Z (forced institutional/index selling of newly spun-off subsidiaries).
- **Event calendar & coverage:**
  - Parsed all 44 quarterly EDGAR `form_2016Q1.idx`–`form_2026Q4.idx` files: **224** unique Form `10-12B` CIKs (56 with explicit `EFFECT` filings).
  - Mapped **163 / 224 (72.8%)** CIKs to tickers via EDGAR `company_tickers.json`, cached submissions JSONs, normalized company-name matching against `episodes_classified.parquet`, and live EDGAR submissions API fetches for the 66 unmapped CIKs (at ~6.5 req/s with descriptive User-Agent).
  - Matched **134** genuine new-listing common-stock episodes from `10-12B` + **28** additional from Alpaca `corp_actions.json` `spin_offs` = **162** total common-stock spin-offs (2016–2026); **144** outside the S&P 500 (58 dev, 86 test).
- **Primary $5M results (Window A: first 1–10d using day-0 close >= $5 & day-0 dv >= $5M, proxy cost from first valid CS20; Window B: post-spin rebound with exact PREREG eligibility/costs at Day+20):**
  - Total eligible events: **n = 77** (dev 32, test 45) for Window A; **n = 81** (dev 33, test 48) at Day+20. Sensitivity $1M: **n = 89** (Window A), **n = 96** (Day+20). Fails `>= 150` events at both thresholds.
  - Window A `Day0 open->close (long)`: dev mean +4.501% (driven by 1 outlier in 2020: 2020 n=3 mean +62.44%, 2016–2019[FLAG] n=29 mean -1.49%), **trim1% -1.228%**, med +0.424%, t_d +0.85, MDE IR 0.549, cost/side $200/$10k/$100k = 0.936%/0.945%/0.966%. Test: mean +2.176%, trim1% +1.142%, med -0.399%, cost/side 1.339%, **net -0.503%** (1.5x -1.842%, 2x -3.181%).
  - Window A `Day0 close->+5d (long)`: dev mean -1.389%, trim1% -2.178%, med -1.334%, t_d -0.57, net -3.279%; test +1.275%, net -1.403%. Shorting Day0 close->+5d: dev +1.389% gross, **-0.500% net**; test **-1.275% gross, -3.954% net**.
  - Window B `Day+10 close->+10d`: dev n=33, mean +0.160%, trim1% -0.515%, med +0.410%, t_d +0.10, cost/side 1.061%, **net -1.963%** (2016–2019[FLAG] +1.43%, 2020 -9.07%); test n=43, mean +1.306%, trim1% +0.640%, net -1.355%.
  - Window B `Day+20 close->+5d` (exact PREREG): dev n=33, d=27, MDE IR 0.539, mean +0.222%, trim1% -0.669%, med -0.320%, t_d +0.35, cost/side $200/$10k/$100k = 0.961%/0.967%/0.982%, **net -1.713%** (Stress A -2.680%, Stress B -3.648%; 2016–2019[FLAG] -0.55%, 2020 +12.15%). Test: n=48, mean -0.728%, trim1% -1.233%, med -1.030%, cost/side 1.314%, **net -3.357%**.
  - Window B `Day+20 close->+10d` (exact PREREG): dev mean -0.573%, trim1% -1.773%, med -1.640%, net -2.433%; test mean -0.066%, net -2.566%.
  - Sensitivity $1M: same failure — `Day+20->+5d` dev n=37, mean +1.016%, trim1% +0.243%, cost/side 1.021%, net -1.026%; test n=59, mean -1.086%, net -3.694%.
- **Long-only viable:** No.

### 3. Post-Earnings Drift & Reaction — EDGAR 8-K Item 2.02 (RETEST) — DROPPED
- **Published mechanism & decay source:** Martineau (2022), *Critical Finance Review* 11(3–4):613–651, "Rest in Peace Post-Earnings Announcement Drift", https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3111607 (documents post-2006 disappearance of PEAD in US equities).
- **Coverage:**
  - Ticker-only EDGAR map covered 1,296/3,448 (37.6%) of dev `elig5` symbols and 1,652/5,532 (29.9%) overall.
  - Adding normalized company-name matching to the FTD `episodes_classified.parquet` universe raised coverage to **1,599/3,448 (46.4%)** in dev and **1,979/5,532 (35.8%)** overall, producing **43,723** eligible primary `$5M` events (18,336 dev, 25,387 test) and **56,705** sensitivity `$1M` events (25,044 dev, 31,661 test).
- **Primary $5M results (dev 2016–2020 cutoffs applied out-of-sample to test 2021–2026):**
  - `Top 20% EAR (>= +5.36%), close->+5d`: dev n=3,668, d=775, MDE IR 0.101, mean +0.157%, trim1% -0.155%, med -0.163%, t_d +1.99, cost/side $200/$10k/$100k = 0.661%/0.667%/0.682%, **net -1.177%** (Stress A -1.844%, Stress B -2.511%; 2016–2019[FLAG] +0.24%, 2020 -0.13%). Test: n=5,436, mean +0.090%, trim1% -0.213%, med -0.035%, cost/side 0.720%, **net -1.351%**.
  - `Top 20% EAR, close->+10d`: dev mean +0.256%, trim1% -0.147%, med -0.107%, t_d +2.68, cost/side 0.669%, **net -1.083%** (2016–2019[FLAG] +0.32%, 2020 +0.05%). Test: mean +0.167%, trim1% -0.201%, med +0.070%, cost/side 0.724%, **net -1.280%**.
  - `Top 10% EAR (>= +9.24%), close->+10d`: dev n=1,834, MDE IR 0.115, mean +0.262%, trim1% -0.169%, med -0.134%, t_d +0.80, cost/side 0.715%, **net -1.168%**. Test: n=3,021, mean +0.028%, trim1% -0.363%, **net -1.503%**.
  - `Top 20% EAR, nextOpen->+10d`: dev mean +0.210%, trim1% -0.190%, med -0.196%, cost/side 0.659%, **net -1.108%**; test mean +0.153%, **net -1.274%**.
  - `Top 20% Gap (pre/post-market filings, >= +4.19%), open->+10d`: dev n=3,454, MDE IR 0.104, mean +0.142%, trim1% -0.293%, med -0.276%, t_d +0.19, cost/side 0.672%, **net -1.202%**; test n=5,051, mean +0.326%, trim1% -0.126%, **net -1.119%**.
  - `Bot 20% Gap (long fade, <= -3.22%), open->+5d`: dev n=3,454, MDE IR 0.100, mean +0.489%, **trim1% +0.121% (<0.40%)**, med +0.405%, t_d +2.76, cost/side 0.669%, **net -0.849%** (Stress A -1.518%, Stress B -2.187%; 2016–2019[FLAG] +0.70%, 2020 -0.28%). Test: n=5,641, **mean -0.078%**, trim1% -0.472%, med -0.257%, **net -1.541%**.
  - `Bot 10% EAR (short), close->+10d`: dev mean -0.356%, trim1% -0.679%, net -1.854%; test mean +0.026%, net -1.538%.
  - **Sensitivity $1M:** `Top 20% EAR, close->+10d` dev n=5,009, mean +0.294%, trim1% -0.172%, med -0.236%, cost/side 0.708%, net -1.123%; test n=6,584, mean +0.275%, net -1.221%. `Bot 20% Gap, open->+5d` dev mean +0.405%, trim1% +0.003%, net -0.990%; test mean -0.263%, net -1.752%.
- **Long-only viable:** No. High event-window spreads (~0.65%–0.76%/side) and zero trimmed drift confirm PEAD decay in 2016+.

### 4. Forward Splits Outside the S&P 500 — Post-Ex-Date Window (RETEST) — DROPPED
- **Published mechanism source:** Ikenberry, Rankine & Stice (1996), *JFQA* 31(3):357–375, "What Do Stock Splits Really Signal?", https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7929; Ikenberry & Ramnath (2002), *RFS* 15(2):489–526.
- **Recount & window:** Pre-ex-date "forward split run-up" was already dropped; tested materially different post-ex-date holds (1–10d from ex-date open or close) on Alpaca `corp_actions.json` `forward_splits` (991 raw events 2016–2026) joined to the frozen non-S&P-500 common-stock universe.
  - **Primary $5M:** **n = 125** in 2016–2026 (**55 dev**, **70 test**) — fails `>= 150` event count!
  - **Sensitivity $1M:** **n = 159** (71 dev, 88 test) — cannot rescue failed primary per `ADDENDUM-coverage.md`.
- **Primary $5M post-ex-date long results (all negative):**
  - `oc_1` (ex-date open->close): dev n=55, d=54, MDE IR 0.381, mean -0.235%, trim1% -0.479%, med -0.156%, t_d -0.58, cost/side $200/$10k/$100k = 0.397%/0.400%/0.408%, net -1.035% (2016–2019[FLAG] -0.76%, 2020 +1.86%). Test: n=70, mean -1.628%, trim1% -1.759%, med -1.619%, t_d -4.07, cost/side 0.654%, net -2.936%.
  - `oc_5` (ex-date open->+5d): dev mean -1.228%, trim1% -1.459%, med -0.837%, t_d -2.08, cost/side 0.420%, net -2.068%; test mean -2.541%, trim1% -2.927%, med -2.064%, t_d -2.98, cost/side 0.682%, net -3.904%.
  - `oc_10`: dev mean -1.543%, net -2.412%; test mean -1.546%, net -2.885%.
  - `cc_5` (ex-date close->+5d): dev mean -1.433%, trim1% -1.556%, med -0.947%, t_d -2.18, cost/side 0.426%, net -2.285%; test mean -0.668%, net -2.029%.
  - `cc_10`: dev mean -1.261%, net -2.135%; test mean -0.297%, net -1.627%.
  - **Sensitivity $1M:** `oc_5` dev n=71, mean -1.705%, trim1% -1.892%, cost/side 0.454%, net -2.614%; test n=88, mean -2.790%, net -4.428%.
- **Long-only viable:** No (negative across every post-ex-date horizon on both dev and test).

## Scripts & Artifacts
- `/workspace/strategy-scout-research/screens/event1227_build_panel.py` -> `screens/event1227/panel_lean.parquet`, `ctrl_elig5.parquet`, `ctrl_elig1.parquet`
- `/workspace/strategy-scout-research/screens/event1227_splits_and_earn.py`
- `/workspace/strategy-scout-research/screens/event1227_spin_prep.py` -> `screens/event1227/f10_mapped.pkl`, `f10_edgar_cache.json`
- `/workspace/strategy-scout-research/screens/event1227_spinoffs.py`
