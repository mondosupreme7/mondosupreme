# Candidate: Lazy Prices — 10-K / 10-Q Textual-Change Signal (3-Month Hold)

- **Area:** 3. Event-driven ideas (SEC filings)
- **Screened:** 2026-12-24 14:49 ET
- **Verdict:** PASS (>= 0.40% gross edge/trade, free 2016+ data)
- **Source:** Lauren Cohen, Christopher J. Malloy & Quoc Nguyen, "Lazy Prices," *The Journal of Finance* 75(3), June 2020, pp. 1371–1415 — https://doi.org/10.1111/jofi.12885 (SSRN: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3254078; Alpha Architect summary: https://alphaarchitect.com/lazy-prices/; Papers With Backtest: https://paperswithbacktest.com/strategies/lazy-prices; OSF OOS preregistration: https://osf.io/jh49e/wiki).
- **Mechanism:** Investor inattention to year-over-year textual changes in routine SEC Form 10-K and 10-Q filings. Corporations default to boilerplate templates; large breaks from prior-year wording (measured by cosine similarity, Jaccard similarity, minimum edit distance, or simple similarity) predict declining future earnings, profitability, adverse news, and higher bankruptcy risk. Crucially, the paper documents no filing-day announcement reaction; returns build over 3–6 months and do not reverse.
- **Universe:** US common stocks filing Form 10-K and 10-Q on SEC EDGAR. Liquid names: "changers" average $3.5B market cap in the paper, with shorting fees below the long side's.
- **Holding period:** 3 months (monthly rebalance of overlapping 3-month cohorts; enters the month after public filing — strict 1-month formation lag).
- **Data needed (free, 2016+):** SEC EDGAR 10-K and 10-Q filings (free EDGAR API / bulk submissions) + Yahoo Finance daily OHLCV.
- **Published out-of-sample / post-publication evidence:** Original sample covers all US 10-K/10-Q filings from 1995–2014 (working paper 2016; published *JF* June 2020). An OSF preregistered out-of-sample replication (`LazyAlpha Phase 1`, https://osf.io/jh49e/wiki) is underway for US small-cap 10-K MD&A changes over 2016–2024, but no completed peer-reviewed post-2014 US return replication was located. Strategy Tester's 2016–2026 test will serve as true out-of-sample validation.
- **Gross edge estimate per trade:**
  - Quintile long-short (long Q5 non-changers, short Q1 changers, 3-month hold): **58 bps/month** value-weighted (t = 3.59; 18–45 bps/month equal-weighted; Alpha Architect cites 30–60 bps/month, up to 7.6%/yr). Over a 3-month hold: **~1.74% per 3-month trade** (0.58% × 3), >4x the 0.40% bar.
  - Targeted section/sentiment-weighted variant (MD&A / Risk Factors / negative-sentiment changes, *JF* 2020 abstract): up to **188 bps/month** (>22%/yr), or **~5.6% per 3-month trade**.
- **Decay & implementation caveats:**
  - Most of the alpha comes from the **short side (changers)**; Strategy Tester should test both the long-short spread and standalone long-only non-changers vs SPY (per Dec 23 cost-check template) and short-only changers vs SPY.
  - The authors note the effect is weaker when more investors download both current and prior filings via EDGAR logs; post-2020 automated NLP/LLM parsing creates real decay risk that must be tested on 2016–2026.
