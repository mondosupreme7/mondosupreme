# Catalyst event dataset: method and limits (paper only, informational, not advice)

Built 2026-12-16 (ET) by build_events.py and frozen before any trade was simulated (sha256 in events_summary.json).
events.csv = catalyst-labeled ticker-days, Jun 3 2024 to Nov 30 2026. events_all.csv (all 26,400 candidates, including 'none')
is rebuilt by build_events.py and is not committed (size).

## Step 1: candidates (the live news proxy, rules.md lines 17-19)
Every name-day with |gap| >= 3% vs prior close, prior close >= $5, 3-month ADV >= $50M, no leveraged/inverse ETF or warrant/unit/right,
and relative volume >= 2x (max of premarket and first-5-minute volume vs the prior 9 sessions). Source: the Alpaca SIP day files built for
#217/#222 (SIP daily bars, adjustment=all, for gap/ADV/Rule 201; SIP 5-minute bars for RVOL; SIP 1-minute bars for the replay).
Robinhood check: daily bars from Robinhood get_equity_historicals for a fixed sample (every 400th candidate, 66 name-days) give the same gap
within 0.05 percentage points on 66/66. Robinhood minute bars before ~2026-10-28 are interpolated filler (probe ADSK 2024-06-03: 40 bars,
all volume 0, one price), so they are rejected and Alpaca SIP minute bars are used.

## Step 2: catalyst labels (point-in-time public sources, no manual edits)
- earnings: a Robinhood get_earnings_calendar report (read-only; queried per event day for that day's candidates) dated the event day with
  timing am/unknown, or dated from the prior session to the day before with timing pm (or a non-trading day in between); or an SEC 8-K with
  Item 2.02 accepted in the filing window. 6,341 of 6,537 earnings labels come from Robinhood.
- Filing window: prior session 16:00 ET to event day 16:00 ET (acceptanceDateTime, SEC EDGAR submissions API). 8-K, 8-K/A and 6-K.
  For filings with Items 2.02/5.02/7.01/8.01 (and every 6-K) the primary document and up to two EX-99 exhibits were read (9,713 filings, 0 missing).
- fda_biotech: filing text matches FDA/trial terms (FDA, PDUFA, EMA, CHMP, complete response letter, clinical hold, topline results, primary endpoint,
  pivotal trial, Phase 1-3 results, BLA/NDA, breakthrough therapy, marketing authorization) and the issuer SIC is 2833-2836/8731, or the text
  has a strong term (FDA, PDUFA, complete response letter, clinical hold) in a 7.01/8.01/6-K.
- guidance: raise or cut wording within a sentence of guidance/outlook/forecast in a 2.02/7.01/8.01/6-K text. Detail = raise / cut / mixed.
- exec_departure: Item 5.02 and a departure word (resign, retire, step down, depart, terminat, separat, ...) within 200 characters of an officer title
  (CEO, CFO, COO, president, chair, founder).
- Precedence: fda_biotech (when not also earnings) > earnings > guidance > exec_departure. All flags are kept as columns.
- Name-days with none of these are 'none' and are not events.

## Fields
date, ticker, catalyst_type, catalyst_detail, direction, gap_pct, rvol (SIP), prev_close, adv_musd, window, earnings_rh (report date and timing),
edgar_items, sic, flag_* columns, shares_out_pit_sec (latest SEC dei:EntityCommonStockSharesOutstanding filed on or before the date),
float_rh_current (Robinhood float, snapshot as of float_rh_asof = 2026-12-15, NOT point in time), label_source.

## Limits (honest)
- No headline feed covers 2024-2025: Alpaca/Benzinga news on these keys starts 2026-04-29, so news headlines are not used.
- 246 of 2,016 tickers have no current SEC CIK (delisted, renamed, some ADRs/ETFs); their days can only get the Robinhood earnings label.
- Many catalysts are press releases with no 8-K (common for FDA news and for foreign issuers), so fda_biotech, guidance and exec_departure are
  undercounted; the regexes are approximate and were not hand-checked; exec departures rarely move a stock 3% alone, so some of those labels are
  coincident rather than causal. Earnings labels are the most reliable.
- About 74% of candidates got no label ('none'). They are excluded; the live engine trades them too.
- Float is not point in time (Robinhood snapshot); SEC shares outstanding is a point-in-time stand-in.
