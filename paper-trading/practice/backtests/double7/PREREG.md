# Pre-registration: Connors "Double 7", long only, liquid US stocks (PAPER-ONLY study)
Written Fri 2026-12-18, ~11:15 PM ET, before any return for this setup was computed or viewed. Only trades were counted. A study, not a rule change. Strategy Tester runs it; Director decides. **Queue: behind the swing-entry hypotheses and the rubber band study.** Swing entries stay paused; gates unchanged.

## 1. Hypothesis and sources
- **Source:** @W0rkerOfSecrets, https://x.com/W0rkerOfSecrets/status/2129660057700720955 (posted 2026-12-06 2:31 PM ET). It ranks "#1 — Connors Double 7 (mk_connorsdouble7)": "+30.7% net vs SPY −4.6% · 2,298 trades · 51 days · 64% win rate · max drawdown −13.3%". It opens: "I run roughly 1,000 rule-based 'sleeves'... None of them were backtested." Its rules: "the daily close is above its 200-day simple moving average AND is the lowest close of the last 7 days"; exit "at the first close that is the highest close of the last 7 days, or after 60 bars"; a short mirror; "One trade per lane at a time." Execution: "the decision is made on the live bar about 20 minutes before the close, and orders go in as market-on-close." Universe: "about 1,800 US stocks... filtered for liquidity. Plus the ETFs SPY, QQQ, IWM, DIA, XLK, XLF, XLE, SMH, TLT and GLD." It says the fills are "run as specified in Milkman's study" (not identified).
- **Selection bias:** #1 was picked as the best of ~1,000 forward paper sleeves over 20–51 days. The **DSR trial count is ≥1,000**, plus our own logged variants.
- **Original:** Connors & Alvarez, *Short Term Trading Strategies That Work*, TradingMarkets, published Nov 1, 2008 (ISBN 978-0-9819239-0-1; co-author Alvarez's blog says "early 2008"). Ch. 10 rules, quoted from the book: "1. The SPY is above its 200-day moving average 2. If the SPY closes at a 7-day low, buy. 3. If the SPY closes at a 7-day high, sell your long position." It was tested on ETFs (SPY from 1993: 153 trades, "0.85%" avg, "80.4%" correct). **The book has no 60-bar exit and no stop.** The 60-bar exit comes from the post.
- **Post-publication evidence:** Alvarez (2016-02-10, alvarezquanttrading.com/blog/double-7s-strategy/): on SPY and QQQ, "The Double 7's Strategy has not held up as well since 2008", and it "may be too simple so there is no to little edge there anymore." @six7alpha_com (2026-12-15), https://x.com/six7alpha_com/status/2132877885383807093: "We retested 198 published stock-market anomalies on liquid US stocks, 2015-2025. After correcting for testing 198 ideas at once: 0 still significant... Median long-only return fell from +0.15%/mo in the original papers to +0.05%." **Expect rejection.**
- **Hypothesis:** on liquid US stocks, a 7-day closing low above the 200-day SMA is followed by a bounce to a 7-day closing high that beats costs of 0.10%/side, random entries on the same names, and SPY.
- **Post-publication window:** 2009-01-01 onward, reported on its own (2009–2015 from Yahoo). **Stop if the 2009+ edge is near zero** (mean net R ≤ +0.05, or its CI includes 0 and the point estimate is under +0.1R).
- **How ours differs from the post:** long only (no short mirror); next-open entry and exit in P0 (the post decides ~20 min before the close and trades MOC; P1 tests a fillable version of that); common stocks only, no ETFs, with a fixed liquidity screen; inactive/delisted symbols included; 0.10%/side costs (the post charges 5 bps on auction fills).

## 2. Universe and data (point-in-time)
- US common stocks and ADRs on NYSE, NASDAQ, ARCA, AMEX or BATS, **including symbols Alpaca lists as inactive/delisted**. ETFs, SPACs, units, warrants and preferreds are excluded. No free point-in-time index membership exists.
- Eligible at the signal close t: raw (as-traded) close > $10 and 20-day average dollar volume ≥ $100M, both known at t. A delisting exit uses the last available close.
- **Data:** Alpaca historical SIP daily bars, 2016-01-04 onward (free with the paper keys; split-adjusted for signals, raw for the price screen). Yahoo v8 chart adjclose for 2003–2015 (needs 200-day warmup before 2005). Signals use data through the signal close only.

## 3. Rule P0 (primary; only P0 can pass)
- **Signal at close t:** split-adjusted close > its 200-day SMA (closes t−199..t) AND close ≤ the lowest close of t−6..t (ties count, Alvarez "Method 1").
- **Entry:** buy at the **open of t+1**. One position per name; signals while held are ignored.
- **Exit:** at the first close (entry day or later) that is ≥ the highest close of the last 7 sessions, sold at the next open; otherwise at the open after the **60th session held**. No stop-loss.
- **R for reporting:** there is no stop, so 1R = a notional 2 × ATR14 (Wilder, known at the signal close) as a fraction of the entry price. R = net % return ÷ that fraction. **Primary: mean net R.** Also report mean net % per trade and holding days.

## 4. Variants (4 pre-declared, cap 6; log all, including failures)
- **P0:** section 3.
- **P1, fillable at-close entry:** at 15:50 ET, p = the close of the 15:49 one-minute SIP bar. The signal uses p in place of close t: p > SMA200 (closes t−199..t−1 plus p), p ≤ min(closes t−6..t−1, p), raw p > $10, and ADV20 through t−1 ≥ $100M. If it signals, send a market-on-close buy filled at the official closing-auction price. Exits are decided the same way at 15:50 on a later day (p ≥ max of the prior 6 closes and p, or the 60th session) and sold MOC. If a name has no 15:49 bar, there is no P1 trade that day. Needs minute bars; if they are unavailable, mark P1 untestable.
- **P2:** no 200-day filter. **P3:** no 60-bar time stop.

## 5. Costs, sizing, split
- Verdict at **0.10%/side**; 0.05%/side for reference; **0.15%/side** as a stress line. Sizing at **half-Kelly or less**, from deflated estimates. Paper only.
- **Split:** Strategy Tester's usual **dev 2005–2015 / test 2016–latest** applies.

## 6. Controls
- **(a) Any eligible day:** same names, same entry timing, exits and costs, with random entries on eligible days (close > SMA200, liquidity screen), matched to P0's trade count, 1,000 draws. Empirical p = share of draws ≥ P0; it must be < 0.05.
- **(b) RSI(2) overlap:** RSI(2) was rejected in PR #258 (+0.028R over 1,025 trades, negative at 0.10%/side). Its signal is close > SMA200 and RSI(2) < 10. Report the % of P0 entries whose signal falls within ±2 sessions of an RSI(2) signal on the same name, and P0's result with those overlapping trades excluded.

## 7. Trade-count estimate (signal count only, no returns)
- Alpaca SIP, entries 2016-10..2026-12-17 (200-day warmup eats most of 2016): **53,053 P0 trades** on 1,804 names (192 now inactive). 18,152 entries in 2016–2020 and 34,901 in 2021–latest; 10,857 in Jul 2025–Nov 2026. Median hold 7 sessions; only 8 exits hit the 60-bar stop. 56.8% of P0 signals fall within ±2 sessions of an RSI(2) signal on the same name. **The ≥150-trade minimum is easily met.** Trades cluster on the same days (median 15 entries a day), so the day-clustered design effect matters.

## 8. Pass bar (P0 only, test period, at 0.10%/side; all must hold)
1. **Sample size first:** required n = ((1.96 + 0.84) × SD / 0.2R)² × day design effect, and MDE = 1.96 × SD × sqrt(design effect) / sqrt(n), using this study's own SD. Below 150 trades or below the required n means FAIL (insufficient sample).
2. ≥150 test trades; mean net ≥ **+0.2R**; most quarters positive; **Jul 2025–Nov 2026** positive on its own.
3. Day-clustered bootstrap 95% CI lower bound > 0.
4. Both halves (2016–2020 and 2021–latest) have mean net return per trade minus SPY's return over the same holding window > 0.
5. Beats control (a), p < 0.05. Report the result excluding RSI(2)-overlapping trades (b).
6. 2009+ post-publication window reported on its own; stop if near zero.
7. DSR with a trial count ≥ 1,000 plus logged variants. Any later tweak is a new hypothesis.
