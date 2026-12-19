# Pre-registration: SetupAlpha Bollinger pullback on point-in-time S&P 500 (PAPER-ONLY study)
Written Fri 2026-12-18, ~10:58 PM ET, before any return for this setup was computed or viewed. A study, not a rule change. Strategy Tester runs it; Director decides. **Queue:** behind the pending swing-entry hypotheses and the rubber band study. Swing entries stay paused; swing gates unchanged.

## 1. Hypothesis and source
- **Source:** SetupAlpha (@SetupAlpha), https://x.com/SetupAlpha/status/2124846720471179324, posted 2026-11-23 7:45 AM ET. Rules, quoted from the full text (note_tweet): "LowerBand = MA(C, 20) - 2.5 * StdDev(C, 20)"; "Universe = historical S&P 500 stocks, long only."; "A stock qualifies at the close when all five conditions hold. - C > MA(C, 200) - MA(C, 200) is higher than the prior day - MA(C, 50) > MA(C, 100) - SPY RSI(2) < 50 - Stock RSI(2) < 50"; "place a next-day limit buy at LowerBand (10% of equity per position)"; "If more qualify than open slots allow, rank by 200-day return (highest first)."; "Exit at the next open whenever Stock RSI(2) > 70 at the close."; "Entries fill intraday on resting limits and must trade 0.1% below LowerBand to trigger, with $0.005/share commissions ($1 min)." Header: "Daily data. Up to 10 positions. One exit rule."
- **Claims:** the text gives no performance numbers. The attached chart ("SetupAlpha_Free_MeanReversion_Strategy" vs "Benchmark_SPY", ~2000 to 2026, equity from ~$100K) is unquantified. In replies the author says it is "a demo strategy that I don't trade live"; @rd2k notes the "Start date is putting in a lot of work on that equity curve".
- **Where the Director summary differs from the post:** (1) "SMA200 rising" is SMA200(t) > SMA200(t−1), not vs 20 sessions ago. (2) The fill needs price to trade **0.1% below** the band, not just low < limit. (3) The post fixes 10% of equity per position. (4) The post uses $0.005/share commissions. P0 follows the post; our 0.10%/side cost floor still applies.
- **Hypothesis:** the pullback-to-lower-band entry adds edge over plain RSI(2) dip-buying and over random entries on the same names, after 0.10%/side.
- **Post-publication / decay check:** the post is from 2026-11-23, so all history before it is pre-publication. Report 2026-11-24 to latest on its own (short; keep logging forward). Origins: Bollinger, *Bollinger on Bollinger Bands* (McGraw-Hill, 2001); Connors & Alvarez, *Short Term Trading Strategies That Work* (2008), RSI(2). McLean & Pontiff (2016), *J. Finance* 71(1): 5-32: anomaly returns are lower post-publication. @six7alpha_com, https://x.com/six7alpha_com/status/2132877885383807093 (2026-12-15): "retested 198 published stock-market anomalies on liquid US stocks, 2015-2025. After correcting for testing 198 ideas at once: 0 still significant. 12 cleared p < 5%; about 10 would by chance. Median long-only return fell from +0.15%/mo in the original papers to +0.05%." Expect rejection; **stop if the edge is near zero**.

## 2. Universe and survivorship (point-in-time)
- S&P 500 members as of each signal date, from fja05680/sp500 on GitHub (historical constituents incl. removed names); cross-check against Wikipedia's S&P 500 changes table and flag mismatches. Delisted and acquired names stay in while they were members; a delisting exit uses the last available close. If a member's price history is missing, log it as a coverage gap, never drop it silently.
- Indicators need 200 sessions of history; a member without it is ineligible.

## 3. Rule P0 (the post, as written)
- **Setup at close t:** C > SMA200, SMA200(t) > SMA200(t−1), SMA50 > SMA100, RSI(2) of the stock < 50 and RSI(2) of SPY < 50. RSI is Wilder; SD20 is the sample SD (divisor 19). The post does not state either convention; this choice is fixed now.
- **Limit:** next day t+1 only, limit L = SMA20 − 2.5 × SD20, computed at close t. Skip a name already held.
- **Fill:** only if the t+1 low <= L × 0.999; fill at L, or at the open if the open is below L. An unfilled order expires at the close of t+1.
- **Slots:** max 10 positions, 10% of equity each, no leverage; if candidates exceed open slots, take the highest 200-day return (C(t)/C(t−200) − 1).
- **Exit:** at the next open after a close with stock RSI(2) > 70. No stop or time stop (none in the post).
- **R:** primary metric is net return per trade (%). Also report R vs a notional risk of 2 × ATR14 (Wilder, at close t): net return / (2 × ATR14 / entry).

## 4. Data, costs, sizing
- Alpaca SIP daily bars (split/dividend-adjusted) 2016+; Yahoo v8 adjclose pre-2016, noted as fallback. Point-in-time: all inputs use data through close t only.
- **0.10%/side floor** for the verdict; 0.05%/side reference; 0.15%/side stress (limit fills can still face adverse selection; exits trade at the open).
- Sizing half-Kelly or less, from deflated estimates. Paper only.

## 5. Controls
- (a) **Any eligible day:** same names, same exits and costs, random entries at the next open on eligible days (members with history), matched trade count, 1,000 draws; empirical p < 0.05 required.
- (b) **Plain RSI(2):** rejected in PR #258 at +0.028R over 1,025 trades, negative at 0.10%/side. Run its spec on this universe and period; report P0 minus RSI(2) per trade with a day-clustered 95% CI (the increment over RSI(2)).

## 6. Variants (4 pre-declared, cap 6; log all, report all)
- **P0 (primary):** section 3. Only P0 can pass.
- **P1:** next-open entry instead of the limit.
- **P2:** limit at SMA20 − 2.0 × SD20 (fill at 0.1% below that band).
- **P3:** no SPY RSI(2) < 50 filter.

## 7. Pass bar (P0 only, at 0.10%/side; all must hold)
1. **Sample size first:** before returns, count fills and compute required n = ((1.96 + 0.84) × SD / 0.2R)^2 × day design effect and MDE = 1.96 × SD × sqrt(design effect) / sqrt(n). If n < 150 or below the required n, verdict FAIL (insufficient sample).
2. >= **150** test trades; mean net >= **+0.2R** (notional-risk R); most quarters positive; **Jul 2025-Nov 2026** positive on its own.
3. Day-clustered bootstrap 95% CI lower bound > 0.
4. Both halves, 2016-01-04..2020-12-31 and 2021-01-01..latest, have mean net return per trade minus SPY's return over the same holding window > 0.
5. Beats both controls: p < 0.05 vs (a), and the increment over RSI(2) (b) > 0 with CI lower bound > 0.
6. Report DSR against the logged trial count. Any later tweak is a new hypothesis.
7. Secondary, portfolio level (10 slots): CAGR, max drawdown, Sharpe, exposure, vs SPY in both halves.
