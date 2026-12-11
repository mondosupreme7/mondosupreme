# Paper day-trade book — draft rules (v1.3)

**Paper only.** No broker, no live orders, no funded account, no spending. Informational only, not financial advice. No edge found: the v1.1 baseline was +0.039R (95% CI -0.062 to +0.142), negative at 0.10% per-side costs, and every pre-registered variant failed. Nothing here is a claim that these setups make money. Kept completely apart from the $1,000 swing-stock book and the $1,000 crypto sleeve: no shared cash, risk, or results.

- Starting equity **$1,000** (paper). Opened **Mon 2026-11-30**; created at the `createdAt` time in `ledger.json` (1:03 PM ET). The first session is the rest of Nov 30 after that time; Tue Dec 1 is the first full session. **No trade is simulated from any bar that starts before `createdAt`.**
- The swing book's SPY-200-day entry gate does **not** apply here. This book has its own intraday regime filter (below).

## Session and holding

- Intraday only. **Every position is flat by 3:55 PM ET** (12:55 PM ET on NYSE 1:00 PM early closes). No overnight holds.
- New entries only **9:35 AM – 3:30 PM ET** (to 12:30 PM on early closes). Nothing in the first 5 minutes.
- No entries inside **8:28–8:32 AM** or **9:58–10:02 AM** (8:30 / 10:00 data releases; the 10:00 window is blocked every day for simplicity), plus listed one-offs (FOMC 2:00 PM: 1:58–2:02 PM on 2026-12-09 and 2027-01-27).
- Skips weekends and NYSE holidays (2026–2027 calendar in `scripts/dtlib.py`, including early closes 2026-11-27, 2026-12-24, 2027-11-26).

## Universe and watchlist

- US stocks/ETFs, price **≥ $5**, 3-month average daily dollar volume **≥ $50M**, **no leveraged or inverse ETFs** (2x/3x/-1x, Ultra, Bull/Bear, inverse).
- Gap **≥ 3%** vs prior close (premarket last before the open, the 9:30 open after) and relative volume **≥ 2x** (premarket volume vs the same window on prior days, or the first 5-minute bar vs prior days' first 5-minute bars).
- **News proxy (explicit):** "gapping on news" means exactly **|gap| ≥ 3% AND relative volume ≥ 2x**. No headline check is required or performed; the script only flags recent earnings as context. Top 8 by |gap| × RVOL. The post-open watchlist is the plan; nothing off it is traded.

## Setups (only these two)

**A. 5-minute opening-range breakout (ORB), 9:35–11:00 AM.** OR = 9:30–9:34 high/low. **Skip ORB** for the name when OR width (high − low, ÷ OR midpoint) is **> 2.5% or < 0.3%** of price (logged; VWAP setup still allowed). Long: buy-stop at OR high + $0.01. Short: sell-stop at OR low − $0.01. Only the first break of the range counts. **Stop: the other side of the opening range** (± $0.01). Target **2R**. Stop moves to **breakeven at +1R**.

**B. VWAP reclaim / rejection, 10:30 AM–3:30 PM, same watchlist.** Built from 5-minute bars made from 1-minute bars; session VWAP from 1-minute typical price × volume.
- Long reclaim: the **3+ consecutive 5-min bars** before the signal bar all closed **at or below** VWAP (a close exactly at VWAP counts as *not reclaimed*), then the signal bar closes **strictly above** VWAP. Buy-stop at the signal bar's high + $0.01 during the following 5 minutes. Stop under the lower low of the signal bar and the bar before it.
- Short rejection (failed rally): the **3+ consecutive 5-min bars** before the signal bar all closed **strictly below** VWAP; the signal bar trades up to VWAP but closes **strictly below** it. Sell-stop at that bar's low − $0.01 during the following 5 minutes. Stop above its high.
- Target 2R, breakeven at +1R.

**One position per ticker per day, maximum** (after any exit the ticker is done for the day). **ORB has priority over VWAP** in the same minute. **Never long and short the same name the same day.**

## Regime filter

- **Longs** only when SPY's prior-day close is **above its 20-day average** (prior-day trend permits) **and** SPY's last completed 1-minute close is **above session VWAP** at the trigger.
- **Shorts** only when SPY is **below VWAP**, the name is **$10+**, it is **not under Rule 201** (not down 10% from the prior close today, and did not trigger it yesterday), and its last 1-minute close is **below its own VWAP** (failed rally). Borrow availability/fees are not checked (no data feed); treat every short as easy-to-borrow only on paper.

## Risk and limits

- From the **Fri Dec 11, 2026** open, risk **0.5% of equity** per trade. The fraction is `sizing.riskPct` in `ledger.json`. Shares = floor(riskPct × equity ÷ |entry − stop|). Then cap the shares so the notional is no more than available cash (cash minus open notional). **Cash only.** `sizing.buyingPowerMultiple` is **1**, so notional cannot exceed cash. **Skip** the trade if that rounds to **0 shares** (`skipped: size rounds to 0 shares`, including when the cash cap is what rounds it to zero) or if the stop is **wider than 2.5% of the entry price** (`skipped: too wide`). Skips are logged in `ledger.json` → `day.blocked`.
- Sessions before Dec 11, 2026 keep the share counts already recorded. Those trades and the equity history are not resized. The prior fraction and buying-power multiple stay on `sizing` for a replay of those sessions only.
- **Max 3 trades/day, max 2 open at once.** **Daily loss stop −4%** of start-of-day equity (realized): no new entries for the rest of the day.

## Entry pause

- From the **2026-12-11** session, `entriesPaused.entries_paused` in `ledger.json` is **true** (`since` **2026-12-11**). While it is true, and the session date is on or after `since`, the engine opens no new paper position. The 9:15 watchlist build, the `paper-trading/watchlists` archive, the shadow log and its settlement, process scoring, `book.json`, and equity updates all keep running. A position that is still open is managed and closed under the same stop, target, breakeven, and flatten rules.
- **Resume:** entries resume only after a variant passes the pre-registered bar (at least 150 trades, net at least +0.2R, day-clustered 95% lower bound above 0, still positive at 0.10% per-side costs, positive in most quarters) AND holds on fresh forward paper data, confirmed by the independent strategy tester. Set `entries_paused` back to false only after that confirmation. Clearing the pause does not remove the drawdown gate.

## Book-level gates

These stay in place after entries resume. They do not place an order.

- **High-water mark.** `riskState.peakEquity` is the highest equity recorded (the start, each session equity, and each later mark). It never moves down. New entries are blocked when equity is 10% or more below that peak. The reason is logged on the day's blocked list (`drawdown block: ...`) and shown on the book. An open position is still managed and closed.
- **Live mean R flag (does not block).** The mean R of closed live trades is compared with **-0.062R**, the v1.1 baseline backtest's day-clustered 95% CI lower bound (640 trades, Alpaca IEX 1-minute bars, 2024-2026, 0.05% per side; the interval was -0.062 to +0.142). When the live mean is below -0.062R, the book sets `liveMeanR.belowBound` and the page shows it. `liveMeanR.blocksEntries` stays false. Below 30 closed trades, the flag includes a note that the sample is under that minimum. The 30-trade note is not a pass or fail line.

## Fill model (simulated from 1-minute Yahoo bars)

- Entry: trigger (or the bar's open if it opened through the trigger) **+ 0.05% slippage** against us. Commissions $0.
- Stops: fill at the stop, or at the bar's open if it gapped through, **then 0.05% slippage**. Flatten exits: 3:55 bar open − 0.05%. Targets: limit fill at the target (or better on a gap).
- If a bar touches both stop and target, the **stop is assumed first** (unchanged in v1.1). On the entry bar only the stop is checked.
- Bars are processed only once completed; each run replays bars since the last processed minute (idempotent).

## Process grading (separate from P&L)

`eod_review.py` scores **0–10 adherence**: 10 minus 2 per violation (unplanned/off-watchlist trade, stop wider than 2.5%, more than one position in a ticker, entry before trigger, oversized, stop widened or honored late, limits broken, entry outside window or in a blackout, entry after the daily stop, not flat by flatten time). Each violation is listed in `reviews/YYYY-MM-DD.md`; `ledger.md` keeps a rolling 5-day process score.

## Daily schedule (for routines)

- 9:15 AM `premarket_plan.py` (pre-open bias and names) → 9:40 AM again (opening-range levels and exact triggers). Writes `plans/YYYY-MM-DD.md` (+ `-preopen.md`) and `watchlist.json`.
- Every 15 min 9:45 AM–4:00 PM `intraday_step.py`.
- 4:10 PM (1:10 PM early close) `eod_review.py`.

## Shadow log (not a live rule)

`stocks/day-trade/engine/scripts/shadow_log.py` runs after the end-of-day review and appends to `stocks/day-trade/shadow.json`. It records signals the live rules blocked, a no-cap exit of each taken trade (same entry and stop, no 2R target, out at the close), and a shadow-only 5-minute VWAP reclaim. Measurement uses 5-minute bars and 0.05% slippage per side. A variant is not a candidate for the live rules until it has at least 60 signals and the lower bound of its bootstrap 95% confidence interval is above 0. Nothing in the log is promoted automatically. v1.2 changes only the risk percent and the cash cap. v1.3 pauses new entries and adds the drawdown gate and the live mean-R flag. Neither change promotes a shadow variant. The shadow log is still not a live rule.

## Changelog

- **v1.3 (2026-12-11).** New entries are paused (`entries_paused` in `ledger.json`, since 2026-12-11) because the v1.1 baseline backtest found no edge. The watchlist, its archive, the shadow log, scoring, and equity updates keep running. An open position is still closed by its stop, target, or flatten. A drawdown gate blocks new entries at 10% below peak equity and stays on after a resume. A live mean-R flag, which does not block, uses the v1.1 95% CI lower bound of -0.062R. Entries resume only after the pre-registered bar and fresh forward paper data, confirmed by the independent strategy tester.
- **v1.2 (effective at the 2026-12-11 open).** New trades risk 0.5% of equity, read from `ledger.json`, then capped so notional does not exceed available cash. The 4x paper buying power is removed. Setups, stops, the 2R target, flatten time, and the −4% daily loss stop are unchanged. Trades already on the book keep their recorded size.
- **v1.1 (2026-11-30, from the replay drill `practice/drills/2026-11-30.md`).** Tightened only; nothing loosened. (1) Stated the news proxy explicitly: |gap| ≥ 3% and RVOL ≥ 2x. (2) Skip when 2%-risk size rounds to 0 shares or the stop is > 2.5% of price (`skipped: too wide`). (3) Skip ORB when the opening range is > 2.5% or < 0.3% of price. (4) One position per ticker per day; ORB has priority over VWAP; never long and short the same name the same day. (5) VWAP setup needs 3+ consecutive 5-min closes on the wrong side before the signal bar, and a close exactly at VWAP is not a reclaim. (6) Same-bar stop and target stays stop-first. The review also grades the stop-width and one-per-ticker rules.
- **v1 (2026-11-30).** Initial draft.
