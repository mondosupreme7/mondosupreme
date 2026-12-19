# Pre-registration: "Daily rubber band" mean reversion (paper only)
Written Fri 2026-12-18, ~10:45 PM ET, before any return for this setup was computed or viewed. A study, not a rule change. Strategy Tester runs it; Director decides. **Queue:** behind the pending swing-entry hypotheses. Swing entries stay paused; gates unchanged.
## 1. Hypothesis and source
**Hypothesis:** on liquid large caps and ETFs, a daily close >= 2 SD below the 20-day average tends to revert toward that average over the next sessions, by enough to clear 0.10%/side costs.
**Source:** @Corki_0x, https://x.com/Corki_0x/status/2133942229215367669 (posted 2026-12-18 10:07 AM ET; unverified, no public account proof). Its rule, quoted: "Buys only when z ≤ −2 and t½ ≤ 60 min"; "Ladders in with 4 slices at z −2 / −2.5 / −3 / −3.5"; "Exits everything once z ≥ −0.25"; "Size = ¼ Kelly, max 10% of a $400K book". z = (P − μ)/σ with μ "the mean of the last 240 one-minute bars"; an Ornstein-Uhlenbeck half-life filter (entry needs t½ ≤ 60 min). Claims: "it makes $4,472.75 a day", "$210,219.36 in 47 days", "1,173 trades closed", "837 winners from 1,173 trades, 71.4% win rate". Losses shown: a stop at z −4.5 (MSTR, −$1,085.42) and a time stop (PLTR, −$65.05).
**How ours differs:** daily bars, not 1-minute; SMA20/SD20 of daily closes, not 240 one-minute bars; US stocks/ETFs on exchanges, not 148 Hyperliquid stock perps (incl. pre-IPO); entry at the next open in one fill, no ladder; no half-life filter; exit z >= −0.5, not −0.25; fixed ATR stop and 10-session time stop (the post gives no stop formula or time-stop length); sizing half-Kelly or less.
**Publication check:** the post is from today, so all history is pre-publication for it; the underlying effect is old academic work. Jegadeesh (1990), "Evidence of Predictable Behavior of Security Returns", *J. Finance* 45(3): 881-898. Lehmann (1990), "Fads, Martingales, and Market Efficiency", *QJE* 105(1): 1-28. de Groot, Huij & Zhou (2012), "Another look at trading costs and short-term reversal profits", *J. Banking & Finance* 36(2): 371-382: reversal can survive costs in the largest stocks, 1990-2009. McLean & Pontiff (2016), *J. Finance* 71(1): 5-32: anomaly returns are lower post-publication. Chordia, Subrahmanyam & Tong (2014), "Have capital market anomalies attenuated in the recent era of high liquidity and trading activity?", *J. Accounting & Economics* 58(1): 41-58: most anomalies attenuated after decimalization. Report **2010-onward (here, all of 2016+) separately**; **if that edge is near zero, stop**.
## 2. Universe (fixed, point-in-time)
- Point-in-time S&P 100 membership is not available free, so use a liquidity screen instead: US common stocks and ADRs, including symbols Alpaca lists as inactive/delisted (limits survivorship bias). A delisting exit uses the last available close.
- Plus fixed ETFs: SPY, QQQ, IWM, DIA, and the 11 sector SPDRs (XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, XLB, XLRE, XLC). An ETF is eligible once it has 20 sessions of history.
- Eligible on the signal day: close > $10 and 20-day average dollar volume >= $100M, both known at that close.
## 3. Rule P0 (fixed)
- Signal at the daily close t: z = (close − SMA20) / SD20 <= **−2.0**. SMA20 and SD20 use closes t−19..t; SD20 is the population SD (divisor 20).
- **Entry:** buy at the **open of t+1**. One position per name; ignore new signals while it is held.
- **Mean exit:** first close with z >= **−0.5**, sold at the next open. Why −0.5: it is "near the mean", like the post's −0.25 exit, but on daily bars it does not wait for a full cross of SMA20.
- **Time stop:** if neither exit nor stop has triggered, sell at the open after the **10th session** held.
- **Hard stop:** entry − **2 × ATR14**, with ATR14 (Wilder) known at the signal close. It fills at the stop, or at the open if the open gaps below it. Skip if the entry open is already <= the stop.
- 1R = entry − stop = 2 × ATR14. R is net of costs on both sides.
## 4. Data feed and point-in-time
- Alpaca historical SIP daily bars (free with the paper keys, 2016+; split/dividend-adjusted). Yahoo v8 adjclose only for pre-2016, if used, and noted. Inactive asset list from Alpaca.
- Every input (z, ATR14, liquidity, SPY 200d) is computed from data through the signal close only.
## 5. Costs and sizing
- Verdict at **0.10%/side**; 0.05%/side for reference. Entries and mean/time exits trade at the open, so opening-auction and first-minutes spreads apply; report results at 0.15%/side as a stress line.
- Sizing **half-Kelly or less**, from deflated estimates. Paper only.
## 6. Controls
- (a) **Any eligible day:** the same names, same entry timing (next open), exits, stop and costs, on random eligible days (matched trade count, 1,000 draws). Report the empirical p; it must be < 0.05.
- (b) **Reference, plain RSI(2):** rejected in PR #258 at +0.028R over 1,025 trades, and negative at 0.10%/side. Run it on this universe and period; the rubber band must beat it.
## 7. Pass bar (P0 only, at 0.10%/side; all must hold)
1. >= **150** test trades; mean net >= **+0.2R**; most quarters positive; **Jul 2025-Nov 2026** positive on its own.
2. Day-clustered bootstrap 95% CI lower bound > 0.
3. Both halves, 2016-01-04..2020-12-31 and 2021-01-01..latest, have mean net return per trade minus SPY's return over the same window > 0.
4. Beats both controls: empirical p < 0.05 vs (a), and mean net R above RSI(2) (b).
5. **Sample size first:** before any return is computed, count P0 signals and compute required n = ((1.96 + 0.84) × SD / 0.2R)^2 × day design effect, and MDE = 1.96 × SD × sqrt(design effect) / sqrt(n), using this study's own SD and clustering. If n < 150 or below the required n, the verdict is FAIL (insufficient sample).
6. Report DSR against the logged trial count. Any later tweak is a new hypothesis.
## 8. Variant log (5 pre-declared, cap 6; all reported)
- **P0 (primary):** section 3.
- **P1:** threshold z <= −2.5.
- **P2:** mean exit at the first close >= SMA20.
- **P3:** P0 only when SPY close > its 200-day SMA at the signal close.
- **P4:** ETFs only.
Only P0 can pass.
