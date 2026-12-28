# Area 3 Dropped Candidates — 2026-12-24 14:49 ET

Area: 3. Event-driven ideas (earnings drift variants, M&A, spinoffs, buybacks, lockup expiries, insider and 13F filings)

1. **Schedule 13D Activist Filing Post-Announcement Drift**
   - Source: Opulence Alpha (Sep 2026), https://opulencealpha.ai/studies/activist-stakes
   - Published edge: US stocks (1995–2026) with a public 13D in the prior 90 days beat the same-day median stock 49% of the time over 1 month and 50% over 3 months (coin flip).
   - Why dropped: No post-filing edge once the 13D is public; abnormal returns accrue pre-filing.

2. **13F Hedge Fund Copycat / Best Ideas Cloning**
   - Sources: Alpha Suite (Nov 2026), https://alpha-suite.org/blog/13f-copycat-strategy-backtest; Schroeder (SSRN 5399672, Sep 2025), https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5399672
   - Published edge: Alpha Suite backtest of 16 famous managers' top-20 13F holdings (~13 yrs, 10 bps cost) returned 14.0%/yr vs 14.3%/yr for SPY (-0.3%/yr; only 4 of 16 beat SPY; Berkshire -3.1%/yr). Schroeder's +24.3% top-quartile figure is ex-post quartile selection, not ex-ante.
   - Why dropped: Negative ex-ante excess vs SPY after the 45-day 13F filing lag.

3. **Open-Market Share Buyback Announcements**
   - Sources: Equibles Research (Sep 2026, 431 US companies, Jul 2025–Jun 2026), https://equibles.com/research/what-happens-after-stock-buyback-announcements-evidence-from-430-companies; ScienceDirect (Jun 2020), https://www.sciencedirect.com/science/article/pii/S0929119919309368
   - Published edge: Equibles +1.51% mean / +0.76% median at 5 sessions is measured from the close *before* announcement (includes announcement pop). Post-announcement drift from session 5 to 20 is only +0.34% mean / +0.26% median (< 0.40%), and by 63 sessions median excess is -0.92% (47.9% beat SPY). Long-run BHAR decayed sharply post-2001.
   - Why dropped: Post-announcement drift below 0.40% and negative median at 63 sessions.

4. **Earnings Announcement Premium (EAP, US Equities)**
   - Source: Heitz, Narayanamoorthy & Zekhnini (*RFS* 2025 / Papers With Backtest, Nov 2025), https://paperswithbacktest.com/strategies/the-disappearing-earnings-announcement-premium (SSRN: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3296537)
   - Published edge: US EAP fell from 46.7 bps/week pre-2004 to **8.3 bps/week post-2004** (statistically indistinguishable from zero) following the 2004 SEC Form 8-K rule change.
   - Why dropped: Decayed to zero in US equities (< 0.40%).

5. **Post-Earnings Announcement Drift (PEAD) — Single-Name Liquid Large-Cap & Breadth Variants**
   - Sources: QuantGPT (Sep 2026, 1998–2026), https://quantgpt.co/library/post-earnings-drift; FinLab (Jun 2026, 19,933 US events, 2016–2026), https://finlab.finance/en/blog/us-earnings-surprise-strategy
   - Published edge: QuantGPT monthly SUE top-20 long-only earned 9.6%/yr vs 9.4%/yr S&P 500 (+0.2%/yr, Sharpe 0.60 vs 0.66). FinLab confirmed single-name surprise barely worked in liquid US large caps over 2016–2026; its 32% CAGR breadth variant uses leveraged ETFs (TQQQ) and paid analyst consensus estimates.
   - Why dropped: Single-name liquid US PEAD decayed below 0.40%; breadth variant fails free-data gate and basic PEAD 20/60d was already skipped by Stock Trader (Dec 24).

6. **Time Will Tell — Advancing vs Delaying Scheduled Earnings Dates**
   - Source: Johnson & So (*JFQA*, 2018), https://www.travislakejohnson.com/pdfs/Johnson%20So%20TWT%202018%20(JFQA).pdf
   - Published edge: +1.3% long advancers vs market, -1.3% short delayers (+2.6% L/S) in the 1 month after scheduling disclosure.
   - Why dropped: Requires proprietary point-in-time historical earnings-schedule revision data (Wall Street Horizon), not available free from 2016+.

7. **Post-Split 12-Month Drift (Ikenberry 1996)**
   - Sources: Trading Studio (Aug 2026), https://blog.tradingstudio.finance/stock-split-performance-event-study/; Quotelinks (Nov 2026, 251 $1B+ splits 2012–2026), https://www.quotelinks.com/research/stock-splits.html; TradeWize (Nov 2026, 912 S&P 500 splits 1990–2026), https://tradewize.io/blog/do-stocks-go-up-after-a-stock-split
   - Published edge: Decayed to zero in aggregate (+0.58% 1Y CAR, t = 0.72 in Trading Studio; 47% beat SPY and -0.8% 24M median vs peers in Quotelinks; 50.4% beat rate and <50% every decade since 2000 in TradeWize).
   - Why dropped: Decayed post-publication.

8. **Merger Arbitrage (M&A Risk Arbitrage)**
   - Sources: Mitchell & Pulvino (*JF* 2001); Alpha Suite (2026), https://alpha-suite.org/strategies/merger-arbitrage
   - Published edge: ~4–6%/yr excess over T-bills (not SPY) with short-put crash beta in market drawdowns.
   - Why dropped: Below SPY excess bar in normal markets and lacks clean free point-in-time deal-terms/termination database from 2016+.

9. **Tech Conference-Driven Return Drift**
   - Source: Vojtko & Dujava (Quantpedia / SSRN 5342359, Jun 2025), https://quantpedia.com/an-empirical-analysis-of-conference-driven-return-drift-in-tech-stocks/
   - Published edge: Event drift around major tech corporate conferences (Apple, Google, Microsoft, etc.).
   - Why dropped: Narrow mega-cap universe with far fewer than 150 independent trades in 2016–2026 and no free standardized conference-calendar dataset.

*(Already dropped/skipped in prior runs: Spin-offs 12M, Insider cluster buys 5–20d, Single insider buys 5–10d, IPO lockup-expiry short, Split-off odd-lot arb, PEAD 20/60d, Earnings-gap continuation, Pre-earnings run-up, Net share issuance #291.)*
