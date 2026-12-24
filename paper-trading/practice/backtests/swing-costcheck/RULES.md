# ST-38 swing cost check: rules written before any result was computed (2026-12-24, ~12:55 ET)
Dev window only: signals 2005-01-01..2015-12-31; bars after 2016-01-29 are dropped at parse and never used. No 2016+ data is computed.
All long-only, daily bars, signal at close t, entry at open t+1. One position per name at a time (new signals ignored while held).
Indicators: RSI Wilder; ATR(14) Wilder; SMA/EMA standard. EMA20 seeded with SMA20.

S1: close>SMA200 and RSI2[t-1]<15 and RSI2[t]>=15. Exit: close>SMA10 (next open), or stop, or time stop: exit at the open of the 11th session after entry (10 sessions held).
   Stop = entry*0.95 (primary). S1b = same with stop = entry - 2*ATR14[signal] (pre-declared alternative).
S2: close>SMA200 and low<=EMA20<=high (touch) and close>open. Target=entry+2*ATR14[signal], stop=entry-1*ATR14[signal].
   Open>=target -> exit at open; open<=stop -> exit at open (gap). Else if low<=stop -> stop (also when both touched). Else if high>=target -> target.
   Time stop: exit at open of the 16th session after entry.
S3: RSI3[t]<10 (no trend filter, as written). Exit: RSI3 close>70 (next open), or time stop at open of the 8th session after entry.
S4: close>max(high[t-20..t-1]) and volume>mean(volume[t-20..t-1]). Exit: close<min(low[t-10..t-1]) (next open). No stop.
Signal exits: decided on close of day d -> fill at open d+1; the stop is checked on day d+1 only if still held (exit at open first).
Delisting/data end: if a held name runs out of bars, exit at its last close.
Stop fills: intraday stop at stop price; if open < stop, fill at open.
Universe eligibility on signal day: point-in-time S&P 500 member.

Metrics: gross mean/median, day-clustered (entry date) 95% CI, net at 0.05/0.10/0.15% per side (multiplicative).
Random control (200 draws, seed 20261224): same entry date and same exit session+timing (open or close), random PIT member with data
  (excluding the traded name), from the S&P 500 universe for all three universes (SPY/QQQ universes have one name).
Template excess check (Director template Dec 23): excess over SPY and over random control, both >= 0.40%.
Pass bar (brief): gross mean >= 0.40%, n >= 150, control percentile > 95, net > 0 at 0.10%/side. Plus coverage rule: if member-day
  coverage < 90%, the missing-name loser bound (missing share imputed at the average losing trade, and at -100%) must stay >= 0.40% gross.
Portfolio: $10,000, 10% of current equity (marked at prior close) per trade, max 10 positions, whole shares not required, 0.10%/side.
  Simultaneous signals ranked by ticker; entries skipped if 10 open or cash short. Equity marked daily at close.
Earnings: 8-K item 2.02 filing dates from EDGAR submissions (local cache), entry date..exit date inclusive.
