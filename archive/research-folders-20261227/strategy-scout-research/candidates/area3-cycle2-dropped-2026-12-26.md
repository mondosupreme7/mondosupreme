# Area 3 (Cycle 2) Dropped Candidates — 2026-12-26 23:52 ET

Area: 3. Event-driven ideas (earnings drift variants, M&A, spinoffs, buybacks, lockup expiries, insider and 13F/13D filings), Cycle 2, with the small-cap / short-horizon angle from the Dec 26 change of focus (outside the S&P 500; holds of about 1–10 trading days).

Paper research only. **Passed: 0.** No returns were measured on the small-cap universe this run: no new candidate had literature evidence of a tradable post-event edge of at least 0.40% per trade over a same-universe control, so no dev-window check was run and the frozen small-cap cost model (smallcap-costmodel-1226 PREREG, PR #462) was not applied.

Read first: candidates/area3-dropped-2026-12-24.md, candidates/smallcap-20d-loser-reversal.md, runs/2026-12-26-smallcap-fast-refocus.md, research/idea-queue.md on main (dropped list). Already screened and not re-proposed: Schedule 13D post-filing drift, 13F copycat, open-market buyback announcements, EAP, PEAD, Time Will Tell, post-split drift, merger arbitrage, tech conferences, spin-offs 12M, insider cluster buys 5–20d, single insider buys 5–10d, IPO lockup-expiry short, split-off odd-lot, earnings reaction / pre-earnings drift (8-K 2.02), 8-K items 1.01/2.01/5.02/7.01/8.01, S&P 400/600 additions, forward splits, de-SPAC, SEO bounce, Decoding Inside Information (director refill, Dec 26).

## Event counts (SEC EDGAR quarterly form indexes, 2016Q1–2026Q4, downloaded this run to sources/area3c2_formidx/)

| Form | Count 2016–2026 | Note |
| --- | --- | --- |
| Form 4 (all transaction types) | 4,119,111 rows | Index rows; includes issuer and reporting-owner rows and all transaction codes, so not a purchase count. |
| Initial SC 13D / SCHEDULE 13D | 13,622 accessions; 13,736 subject rows matched to a 10-K/10-Q/20-F/40-F filer CIK | By year: 2016 1,381; 2017 1,368; 2018 1,338; 2019 1,156; 2020 1,178; 2021 1,612; 2022 1,189; 2023 1,230; 2024 1,074; 2025 1,120; 2026 1,090. 666 accessions had no subject matched. Form name changed to "SCHEDULE 13D" from late 2024. |
| Form 10-12B (spin-off registration) | 224 filings, 224 distinct CIKs | 2016–2020: 120. Includes non-spin-off registrations. |
| SC TO-T (third-party tender) | 1,259 | |
| SC TO-I (issuer tender) | 5,374 | Includes debt and fund tenders. |
| 8-K Item 3.03 (submissions cache, 3,933 CIKs, partial) | 3,524 in 2016+ | Cache is partial, so a lower bound. |
| 8-K Item 5.05 (same cache) | 400 in 2016+ | Partial cache. |

Dividend-initiation phrases, EDGAR full-text search (efts.sec.gov), 8-K, 2016–2026, hits summed by year: "initiates quarterly dividend" 38; "initiation of a quarterly dividend" 70; "initial quarterly cash dividend" 72; "first quarterly dividend" 982 (noisy: also means the first dividend of a fiscal year); "inaugural quarterly dividend" 28. No clean free initiation calendar.

## Dropped

1. **Opportunistic insider purchases (Cohen, Malloy & Pomorski 2012), short horizon, small caps**
   - Sources: PWB replication https://paperswithbacktest.com/strategies/decoding-inside-information (post-publication from Nov 2010: −0.3%/yr, Sharpe 0.01, long-short monthly); Equibles, Aug 20 2026, 47,458 purchases, https://equibles.com/research/what-happens-after-an-insider-buys-evidence-from-47-458-open-market-purchases (routine vs opportunistic split did not reproduce CMP; neither class shows a timing premium that survives a shifted-window placebo; one-month median abnormal return vs the median listed stock +0.12%); Özlen & Batumoğlu, Dec 2025, https://paperswithbacktest.com/strategies/the-death-of-insider-trading-alpha-most-returns-occur-before-public-disclosure (Russell 2000, 2025: most of the edge is before the Form 4 is public); Oenschläger & Möllenhoff, FRL Feb 2025, https://www.sciencedirect.com/science/article/pii/S1544612324015435 (returns negatively correlated with liquidity; vanish when position size is limited).
   - Why dropped: already screened (director refill, Dec 26). New evidence is negative, not new support. One-month median excess +0.12% is far below 0.40%.

2. **Insider purchases far below the 52-week high (Zhao, arXiv:2602.06198v2, Sep 2026)**
   - Source: https://arxiv.org/html/2602.06198
   - Evidence: microcaps $30M–$500M, 2018–2024. The reaction is concentrated on the first session after filing, much of it in the overnight gap after after-close filings. In the subset priced >= $5 with 30-day dollar volume >= $1M, drift over days 2–30 in the quintile farthest below the high is +1.70% (two-way t 0.70), not distinguishable from zero; the paper says whatever drift remains sits in sub-$5 names, and "does not establish ... a profitable trading rule".
   - Why dropped: the tradable post-disclosure drift is insignificant in liquid names; the first-day move is mostly an overnight gap that a follower cannot capture; microcap universe.

3. **Insider cluster / single insider buys, 5–10 days** — already dropped; no materially new positive evidence (InsiderAction Nov 2026: cluster buys beat the typical stock slightly less often than single buys over 12 months; Equibles placebo above). Not re-proposed.

4. **Schedule 13D activist filings, post-filing drift, small caps**
   - Sources: already dropped on Opulence Alpha (Sep 2026) coin-flip result. Quantisnow red-flag track record (flags since Aug 24 2026), https://www.quantisnow.com/red-flags/track-record: 37 activist 13D flags, median vs SPY over 20 days −2.0%, 51% lagged SPY.
   - Count: 13,736 subject rows 2016+ (above), so event count is not the issue.
   - Why dropped: no new evidence of post-filing drift; recent small sample negative.

5. **13G-to-13D conversion (intent switch)**
   - Sources: Blockcircle (Sep 10 2026) https://blockcircle.com/blog/13g-to-13d-conversion-signal; DataSignals Lab (Nov 17 2026) https://datasignalslab.com/blog/13d-versus-13g-activism-in-one-table/. Both describe the mechanism only.
   - Why dropped: no published return study of post-conversion drift found; identifying conversions needs filer-subject pairing across 13G and 13D histories; overlaps the dropped 13D family.

6. **Buyback announcement short-term drift, small caps** — already dropped. Equibles (Sep 2026) post-announcement drift from session 5 to 20 is +0.34% mean / +0.26% median. No small-cap-specific new evidence found. Not re-proposed.

7. **Dividend initiations, short window**
   - Source: Michaely, Thaler & Womack, JF 1995, https://faculty.chicagobooth.edu/-/media/faculty/richard-thaler/assets/files/price-reactions-to-dividend-initiations-and-omissions.pdf. One-year post-event (+2 to +254) excess: +7.5% market-adjusted (EW), +6.0% size-decile adjusted, but **+0.76% (t 0.25) against an industry-and-size matched portfolio**. Boehme & Sorescu, JF 2002, "Underreaction or Product of Chance?" (abstract not loaded; fetch got 403).
   - Why dropped: the drift is a one-year effect that disappears against matched peers; no short-window post-announcement evidence >= 0.40%; no clean free initiation calendar (phrase counts above are small or noisy).

8. **Dividend increases, short window**
   - Source: "Understanding the price reaction to large dividend increases", FRL 2023, https://www.sciencedirect.com/science/article/abs/pii/S1544612323001757. Cites Amihud & Li (2006): abnormal returns to dividend changes concentrate on the announcement day and the day after.
   - Why dropped: the reaction is an announcement-window effect, mostly captured before a post-announcement entry; no evidence of a 1–10 day drift >= 0.40%.

9. **Spin-off early trading / buy after initial selling pressure**
   - Sources: Stock Spinoff Investing (2017), https://stockspinoffinvesting.com/stock-spinoffs-and-indiscriminate-selling/: first five days, spin-offs underperformed by −1.37% (S&P, 1989–2015), −0.94% (HEC Paris), −3.7% (Credit Suisse, bottom on day 5), −2.3% US (Citi); practitioner advice to wait about 6 days, based on a small non-exhaustive small/microcap sample. 12-month spin-off hold already dropped (about 295 US spin-offs 2010–2026).
   - Count: 224 Form 10-12B filings 2016+ (120 in 2016–2020), before liquidity filters. Alpaca spin_offs corporate actions list only 7 events in 2016–2020 (incomplete early).
   - Why dropped: early trading is negative, not a long; the post-selling-pressure rebound has no measured per-trade edge vs a control; dev count 120 before filters is under 150; spin-off price adjustment is not in the universe bars.

10. **Lockup-expiry long-side rebound**
    - Sources: IPO Arc (Nov 7 2026), https://www.ipoarc.com/research/lockup-expiry-2014-2025: 1,187 IPOs, expiry days −1 to +1 −0.1% vs S&P 500 (CI −0.5% to +0.3%), slow downward drift, half the calendar lacks free price history (survivors only). Lambda Finance (Jun 2026), https://www.lambdafin.com/articles/ipo-lockup-expiration-impact: mean −4.8% in the 10 days after expiry; "50–60% of the decline is reversed within 60 days" (unsourced, 60-day horizon). IPO lockup-expiry short already dropped.
    - Why dropped: no evidence of a long rebound of >= 0.40% over 1–10 days; lockup dates need prospectus extraction; survivorship in free IPO price data.

11. **Acquirer short-window effect (unanticipated acquirers)**
    - Source: Tunyi, J. Corporate Finance Feb 2021, https://www.sciencedirect.com/science/article/abs/pii/S0929119920302339: unanticipated acquirers earn 7-day (−3,+3) CARs of 5.4% to 7.5%; all acquirers mean 1.2%, median 0.5%.
    - Why dropped: the window is centred on the announcement, so most of it is not tradable after the announcement; no post-announcement drift shown; identifying "unanticipated" deals needs the author's prediction model.

12. **Merger targets after announcement** — merger arbitrage already dropped (deal-spread capture, needs deal terms and termination data). Not re-proposed.

13. **8-K Item 3.03 (material modifications to rights of security holders) and Item 5.05 (code of ethics amendments) drift**
    - Source: Lerman & Livnat (2008), https://pages.stern.nyu.edu/~jlivnat/f8k%20current.pdf, Table 3 Panel D, 2005–2006: 30-day drift +0.71% (3.03, not significant) and +0.97% (5.05, not significant); 60-day +1.45% (3.03, 10% level).
    - Why dropped: 2005–2006 sample only, not significant at 30 days, no post-publication evidence; Item 5.05 has about 400 filings in 2016+ in the partial cache.

14. **Self-tender / issuer tender offers (SC TO-I)** — Lakonishok & Vermaelen (1990) documents price behaviour around repurchase tender offers, mostly around announcement and expiration; SC TO-I mixes debt and fund tenders. No recent post-announcement long evidence found. Dropped for lack of credible short-horizon evidence.

## Data notes
- Small-cap universe (/workspace/smallcap-universe/) read only; nothing committed. Universe prices are raw; usable from 2016 only (README: no free source checked gives pre-2016 prices for delisted non-S&P 500 names), so 1996+ history is not reachable for this universe.
- EDGAR form indexes and full-text search queried with a descriptive User-Agent, well under 10 requests/second.
