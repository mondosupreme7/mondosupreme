# Pre-registration: Dojidad momentum swing setup, 5-EMA/10-SMA cross (PAPER-ONLY study)
Written Fri 2026-12-18, ~11:40 PM ET, before any return for this setup was computed or viewed. Only P0-P4 trade counts were run (entries, exits, holds). A study, not a rule change. Strategy Tester runs it; Director decides. **Queue: behind rubber band, Lag 7, SetupAlpha, Double 7 and turn of the month.** Swing entries stay paused; swing gates unchanged.

## 1. Hypothesis and source
- **Source:** StockTwits "John (aka Dojidad)", https://stocktwits.com/dojidad (joined 2019-05-16; 16,229 followers; Official badge). Notes: /workspace/x-grokbot-trading/accounts-batch1/notes.md. I read the saved copy of his public stream (120 posts, 2026-10-30 to 2026-12-18) and his profile via the public StockTwits API (fetched tonight). His posts, quoted: "Stop loss is just under the 5-day (green line)" (WMT 667914606; ARM 668816767); "Stopped out. Negative momentum" (NKE 668791866); "If the 5-day (green line) trends under the 10-day (yellow line), the probability of a downtrend increases" (MCD 669086225); "I wanted to see confirmation and a gap up open with this sector rise is enough for me to take a position" (MRVL 671879448); "for me, it has to now trend over the 200-day (blue line)" (DELL 672020312). He also uses RSI/MACD, candle patterns and the 21-day "pivot", and his stops vary (5-day, 50-day, 200-day, breakeven). No paid product seen; no audited record.
- **OUR reconstruction:** his "positive momentum" call is partly visual, so the rules below are ours, not his stated system. They leave out RSI/MACD, candles, adds and his discretionary exits.
- **Hypothesis:** on S&P 500 members, buying the next open after the 5-day EMA crosses above the 10-day SMA with the close above the 21-day SMA earns a positive mean net R after 0.10%/side, above random entries on eligible days.
- **Literature (checked via Crossref/CFA digest):** Brock, Lakonishok & LeBaron (1992), "Simple Technical Trading Rules and the Stochastic Properties of Stock Returns", *J. Finance* 47(5): 1731-1764: DJIA 1897-1986, MA buy signals beat sell signals. Sullivan, Timmermann & White (1999), *J. Finance* 54(5): 1647-1691: re-tests BLL with a data-snooping correction. Bajgrowicz & Scaillet (2012), "Technical trading revisited: False discoveries, persistence tests, and transaction costs", *JFE* 106: 473-491: DJIA 1897-2011; per the CFA digest, public technical rules "currently do not have predictive power that exceeds their transaction costs". Strobel & Auer (2018), *IREF* 53: 168-184, asks whether MA-rule predictive power vanishes over time (title only; findings not checked).
- **Post-publication check:** there is no paper by him, and his method's start date is not datable (the account began 2019-05-16; our sample starts 2026-10-30). So the split is **dev 2005-2015, test 2016-2026**. Also report 2019-05-16 onward and Jul 2025-Nov 2026 on their own. **Stop if the test edge is near zero** (net mean within its CI of 0, or not above the control).

## 2. Universe and rule P0 (fixed)
- **Universe:** S&P 500 members on the signal date, from fja05680/sp500 (historical constituents, incl. removed names). Picked over a >$5 liquidity screen because it matches his liquid large caps and avoids survivorship bias when membership is point-in-time. Delisted or acquired names exit at their last close. Missing price histories are logged as coverage gaps, never dropped silently. Needs 200 sessions of history.
- **Indicators at close t:** EMA5 (span 5, adjust=False), SMA10, SMA21, SMA50, SMA200 of adjusted closes.
- **Signal at close t:** EMA5(t) > SMA10(t), EMA5(t-1) <= SMA10(t-1), and close(t) > SMA21(t). **Entry:** buy at the open of t+1. One position per name; ignore signals while held.
- **Stop:** stop = EMA5(t) x (1 - 0.5%), fixed at entry. It fills at the stop, or at the open if the open is below it (checked from t+1 on). Skip the trade if the entry open is already <= the stop.
- **Cross exit:** first close j with EMA5(j) < SMA10(j) and EMA5(j-1) >= SMA10(j-1); sell at the open of j+1. If the stop and the cross exit land on the same open, the stop fill applies.
- **R:** 1R = entry open - stop. R is net of costs on both sides. No time stop, no profit target.

## 3. Data, point-in-time, costs
- Yahoo v8 adjusted daily bars (OHLC scaled by adjclose/close) before 2016; Alpaca SIP daily bars (split/dividend-adjusted) from 2016. No relative-volume input. Every indicator and the membership check use data through the signal close only; no lookahead in membership.
- **Costs:** verdict at **0.10%/side** (must be positive there); 0.05%/side for reference; 0.15%/side stress, since entries, cross exits and gap stops fill at the open.

## 4. Controls
- (a) **Any eligible day:** random entries at the next open on days the name is an S&P 500 member with 200 sessions of history. Same stop rule, same holding-period distribution as P0 (exit at the sampled hold if neither stop nor cross exit fires first), same costs, matched trade count, 1,000 draws. p = share of draws with mean >= P0; must be < 0.05.
- (b) **RSI(2) ETF pullback baseline:** rejected in PR #258 at +0.028R over 1,025 trades. P0 must beat it per trade.
- (c) **Current swing baseline** (PR #257): -0.074R over 122 trades 2017-2024 and -0.34R over 22 trades Jul 2025-Nov 2026. Compare on the same windows. Also report the swing shadow log, which has 0 signals so far.

## 5. Variants (5 pre-declared, cap 6; log every one, failures too). Only P0 can pass.
- **P0:** section 2. **P1:** P0 and close > SMA50. **P2:** P0 and close > SMA200. **P3:** P0 and gap-up confirmation (entry open > signal close). **P4:** P1 + P2.

## 6. Trade-count estimate (counts only, no returns; entries by entry date; data to 2026-12-18)
Point-in-time members; Yahoo pre-2016 plus Alpaca SIP 2016+. **Coverage gap:** 251 of 988 tickers that were members at some point since mid-2004 have no history in either source. Missing members are 33% in 2005, 14% in 2016 and 0% in 2026, so the PIT counts are lower bounds, mostly in dev.
| Period | P0 | P1 | P2 | P3 | P4 |
|---|---|---|---|---|---|
| 2005-2026 | 78,834 | 61,390 | 56,524 | 40,935 | 49,976 |
| Dev 2005-2015 | 34,034 | 26,910 | 25,193 | 16,899 | 22,366 |
| **Test 2016-2026** | **44,800** | 34,480 | 31,331 | 24,036 | 27,610 |
| Test halves 2016-2020 / 2021-2026 | 20,015 / 24,785 | | | | |
| Since 2019-05-16 | 31,826 | | | | |
| **Jul 2025-Nov 2026** | **6,342** | 4,815 | 4,325 | 3,326 | 3,765 |
P0 per entry year: 2005 2,376; 2006 2,877; 2007 2,814; 2008 2,633; 2009 3,085; 2010 2,963; 2011 3,366; 2012 3,366; 2013 3,606; 2014 3,508; 2015 3,440; 2016 3,691; 2017 4,263; 2018 3,662; 2019 4,085; 2020 4,314; 2021 4,476; 2022 3,624; 2023 3,828; 2024 4,380; 2025 4,379; 2026 4,098. Survivorship-biased check (today's 503 members, full history): P0 92,514 total, 47,653 test.
- P0 holds: median 5 sessions, mean 7.6. Exits: stop 61%, cross exit 39%.
- **Clustering:** test P0 averages 16.9 trades per entry date (2,645 dates, 572 weeks). Signals bunch on market-wide up days, and positions overlap (mean hold 7.6 sessions), so trades are not independent. Use a day-clustered (or week-block) bootstrap.
- **MDE (80% power, 5% two-sided, 2.8 x SD / sqrt(n_eff)), in R.** SD of R-multiples is **assumed = 1.0R** (not measured). Test: naive 0.013R; with design effect 2.59 (assumed within-day ICC 0.1) 0.021R; worst case, one date = one observation, 0.054R; week clusters 0.117R. Jul 2025-Nov 2026: 0.035R naive, 0.149R date-worst, 0.323R week-worst. **Sample size is not the constraint.**

## 7. Pass bar (P0 only, at 0.10%/side; all must hold)
1. **MDE first**, recomputed with this study's own SD and clustering before returns are judged. 2. >= **150** test trades; mean net >= **+0.2R**; most quarters positive; **Jul 2025-Nov 2026 positive on its own**.
3. Day-clustered bootstrap 95% CI lower bound > 0 for the net mean. 4. Test 2016-2026 positive and not near zero; both halves (2016-2020, 2021-latest) beat SPY over the same holding windows.
5. Beats control (a) with p < 0.05, and beats (b) RSI(2) and (c) the swing baseline. 6. Report DSR against the logged trial count; any later tweak is a new hypothesis.
7. If it ever trades in paper: size at half-Kelly or less, from deflated estimates. Secondary: portfolio CAGR and max drawdown vs SPY, with a fixed slot cap stated before the run.
- **Verdict before testing:** fully testable (test n = 44,800). But it is a plain short MA cross, the literature finds such rules lose their edge after costs and data-snooping checks, and the tight stop exits 61% of trades. **Expect rejection.**
