# Pre-registration: historical catalyst event study (paper only, informational, not advice)

Written 2026-12-16 (ET) and committed **before any trade in this study was simulated on either window.** The event list
(events.csv) was frozen and hashed (events_summary.json, sha256) in the same commit, before any result existed.
Simulated money only. No brokerage order, account or alert call is made. The swing gates and the live day-trade rules are not changed.

## Question
On historical catalyst days (earnings gaps up and down, FDA/biotech decisions, guidance raises/cuts, executive departures),
do Stock Trader's live day-trade setups, with their exact triggers, stops and targets, have an edge?

## Event list (frozen; METHOD.md)
- Universe = the live news proxy, exactly (rules.md lines 17-19): |gap| >= 3% vs prior close, prior close >= $5, 3-month ADV >= $50M,
  no leveraged/inverse ETFs or warrants/units/rights, relative volume >= 2x (max of premarket and first-5-minute RVOL vs the prior 9 sessions).
  Built from the SIP day files already used by #217/#222 (Alpaca SIP daily for gap/ADV, SIP 5-minute for RVOL).
- Catalyst label, from point-in-time public sources only (METHOD.md has the exact regexes):
  earnings = Robinhood get_earnings_calendar report on the event day (am/unknown) or after the prior close (pm), or an SEC 8-K Item 2.02 in the window;
  fda_biotech = 8-K/6-K text with FDA/trial terms (biotech SIC, or a strong FDA term); guidance = raise/cut wording in an 8-K 2.02/7.01/8.01/6-K exhibit;
  exec_departure = 8-K Item 5.02 with a departure word near an officer title. Precedence: fda (no earnings) > earnings > guidance > exec_departure.
  Window for filings: prior session 16:00 ET to event day 16:00 ET. Name-days with no catalyst found are excluded (kept in events_all.csv as 'none').

## Exact live rules replayed (source quoted in REPORT; engine dtlib.py D.R, rules.md v1.3)
- ORB (rules.md line 23): OR = 9:30-9:34 high/low; skip if OR width > 2.5% or < 0.3%; long buy-stop OR high + $0.01, short sell-stop OR low - $0.01;
  first break only; 9:35-11:00; stop = other side of the OR (+/- $0.01); target 2R; breakeven at +1R.
- VWAP rejection short (rules.md line 27): 10:30-15:30; 3+ consecutive 5-min closes strictly below session VWAP, then a bar that tags VWAP and
  closes strictly below; sell-stop at its low - $0.01 within the next 5 minutes; stop above its high (+$0.01); 2R; breakeven at +1R.
  VWAP reclaim long (line 26) is part of the full rule set (V4-V6).
- Regime (lines 34-35): longs only if SPY prior close > 20-day average and SPY last 1-min close > session VWAP; shorts only if SPY below VWAP,
  trigger >= $10, not Rule 201 (not down 10% today, not triggered yesterday), and the name's last 1-min close below its own VWAP.
- Stop wider than 2.5% of entry -> skip (line 39). Blackouts 9:58-10:02 and FOMC 13:58-14:02 (line 12). Flat 15:55 (12:55 early close).
- Fill model (lines 57-59): entry at trigger or the bar open if through, 0.05% slippage against; stop at stop or gap-through open then slippage;
  target limit fill; same bar stop+target = stop first; entry bar checks the stop only.
- **"Gap-down short below a trigger"** is not a separate live setup (rules.md has only ORB and VWAP). It is defined here as the live short triggers
  (ORB sell-stop below the OR low, VWAP-rejection sell-stop below the signal bar low) on gap-down catalyst events.

## Deviations from the live book (fixed now)
- Each event is replayed alone: no top-8 rank, no 3-trades/day, 2-open or -4% daily-stop caps (book-level limits that would make the sample
  path-dependent). No share-rounding skips (R is per share). Every per-trade rule above is kept.
- Primary data: Alpaca **SIP** 1-minute bars (consolidated, like the live Yahoo feed); events need >= 85% of session minutes. Robinhood minute bars are
  interpolated filler before ~2026-10-28 (probe: volume 0, one distinct price) so they cannot be used for dev. Sensitivity (reported, never used
  for the verdict): Alpaca IEX 1-minute bars, coverage >= 85% (the earlier harness feed). In the test run only, events from 2026-10-28 on also get a
  Robinhood minute-bar cross-check.

## Variants (6, fixed; all at the live 2R target, all catalyst types unless named)
- **V1_gapdown_shorts**: gap-down events (gap <= -3%), live short triggers only (ORB short + VWAP-rejection short).
- **V2_vwap_rejection_shorts**: all events, VWAP-rejection shorts only.
- **V3_orb**: all events, ORB only (long and short, each with its regime gate).
- **V4_all_setups**: all events, the full live rule set (ORB + VWAP reclaim/rejection, ORB priority).
- **V5_all_setups_earnings**: V4 on earnings events only.
- **V6_all_setups_non_earnings**: V4 on fda_biotech + guidance + exec_departure events.
Director's per-setup verdicts: gap-down shorts = V1, VWAP-rejection shorts = V2, ORB = V3.

## Windows and costs
Dev 2024-06-03 to 2025-06-30 (run, then results locked and committed). Test 2025-07-01 to 2026-11-30, run once (cat_run.py refuses a second run).
Costs 0.05% per side (primary) and 0.10% per side (stress).

## Statistics and pass bar (test window; dev is reported, not a gate)
- Expectancy = mean R per trade. 95% CI: day-clustered bootstrap over all window sessions (zero-trade days included), 10,000 resamples, seed 20261216.
- PASS needs all: n >= 150; expectancy >= +0.20R at 0.05%; CI lower bound > 0; expectancy > 0 at 0.10%; positive in more than half of the
  quarters (test: 2025Q3-2026Q4, 6 quarters; an empty quarter is not positive); plus walk-forward and +/-1-step neighbor stability (passbar2.py,
  unchanged) on grid target {none, 1.5, 2, 2.5} x min |gap| {3, 4, 5}%, centre (2R, 3%).
- Six variants are tested; a single pass would still be weak evidence (multiple testing). Failures are reported plainly.
