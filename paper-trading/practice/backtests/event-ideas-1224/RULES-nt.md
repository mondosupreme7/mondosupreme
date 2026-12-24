# RULES-nt: NT 10-K / NT 10-Q late-filing short, dev cost screen

Frozen before any NT return is computed. Dev window only: 2005-01-01 to 2015-12-31. No result on 2016+.

## Events
- Source: EDGAR quarterly form indexes 2002Q1-2015Q4 (data/idx). Forms NT 10-K and NT 10-Q only. Amendments excluded.
- First-time NT filer: the CIK has no NT 10-K or NT 10-Q in the indexes from 2002-01-01 up to this filing.
- Event date t0 = filing date. If the filing is accepted at or after 16:00 ET, t0 moves to the next trading day. If acceptance time is unavailable, the filing date is used.
- Dev event: t0 in 2005-01-01..2015-12-31, and the 60-trading-day exit is on or before 2015-12-31. Events whose exit would fall after 2015-12-31 are dropped.

## Ticker and prices
- CIK to ticker: EDGAR submissions tickers if present; else the modal issuer trading symbol in the SEC insider-transaction submissions table (2015+); else the mapped S&P 500 label.
- Prices: survivorship-free set /workspace/survfree-data/prices.parquet when the label is in it. Otherwise Yahoo v8 chart daily bars for that ticker. No other price source. No gap patching.
- Yahoo adjusted close is used for returns. If Yahoo has no data for the ticker, the event is missing.

## Liquidity filter (point in time)
- On the last trading day before t0: close >= $5, and mean daily dollar volume (close x volume) over the prior 60 trading days >= $5M, with at least 40 observations.
- US listed common stock. OTC-only names are excluded when the exchange is known to be OTC.

## Variants (2)
- NT1: first-time NT 10-K or NT 10-Q. Short at the close of t0+3 trading days. Cover at the close of entry+60 trading days.
- NT2: first-time NT 10-K only. Same entry and exit.
- Short return = -(exit/entry - 1), using adjusted closes. If the stock stops trading before exit, exit at its last available close.

## Controls and costs
- Excess vs SPY = SPY return over the same dates minus the stock return (the short's excess over shorting SPY).
- Random control: 500 draws, seed 20261224. Each draw picks a random stock from the same liquid universe on the entry date, excluding the event stock, held on the same dates, shorted. Excess vs random = mean random-stock return minus mean event-stock return. Percentile = share of draws whose mean control short return is below the strategy mean.
- The random universe is the set of liquid names with prices available on that date (S&P 500 members plus priced NT-universe names).
- Net = gross - 2c, c = 0.05%, 0.10%, 0.15% per side. No borrow fee is modeled; noted as a caveat.

## Statistics
- LB95: day-clustered by entry date, mean - 1.96 x cluster SE.
- ex-2008-09: events with t0 outside 2008 and 2009.
- Positive years: share of entry years with positive excess vs SPY.
- Coverage = priced, liquid, completed events / liquid events identified. If coverage < 90%, apply the missing-name loser bound: missing events assigned the worse of the observed mean and -100% short return (stock doubles), and the result must stay positive.
- MDE: 2.8 x sd / sqrt(N).

## Count-only pass (before freeze)
- First-time NT filings in dev, all filers: 6,862.
- Of these, 2,419 have a resolvable ticker and 870 have a local price file.
- Liquid (price >= $5, ADV >= $5M) among those priced locally: 221. This is a count only, no returns.
- 221 >= 150, so the idea proceeds. The priced-event count after Yahoo coverage is reported with the result.

## Pass bar (all required)
1. N >= 150 trades.
2. Gross short edge >= 0.40% per trade.
3. Excess vs SPY >= 0.40% and excess vs random >= 0.40%.
4. Net positive at 0.10% per side.
5. Positive outside 2008-09.
6. Positive in most years.
7. LB95 > 0.
8. Coverage >= 90%, or positive under the missing-name loser bound.
No filter may rescue a failure. Each variant is a trial.
