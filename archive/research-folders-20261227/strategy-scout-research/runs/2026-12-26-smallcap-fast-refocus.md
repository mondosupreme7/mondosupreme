# Run log — 2026-12-26 small-cap fast-signal refocus

Written Sat Dec 26, 2026, about 4:30 PM ET. Paper research only. No trades, no trading-code or gate changes.

## Focus

Strategy Tester, relaying the owner: re-rank toward stocks outside the S&P 500 and holds of about 1–10 trading days, including overnight and intraday-to-close. Director added S&P 400/600, Russell 2000-type names and liquid Nasdaq non-index stocks; priority families short-term reversal, volume or gap shocks, earnings and 8-K reactions, index-add and split events, short-interest or borrow; screen against a realistic small-cap spread; default filters price >= $5 and ADV >= $5M; coverage means a free survivorship-safe universe including delisted names; refill with up to 5 ranked ideas; note free event calendars.

## Data

- Cached Alpaca SIP daily panel `/workspace/pr389-guardrails/scratch/daily_sip_long.pkl` (adjustment=all, 2016-01-04 to 2026-12-01) was built from the current Alpaca asset list. Only 1,596 of 5,674 Tiingo-listed stocks that stopped trading between 2016 and May 2026 (28.1%) are in it. TWTR, SIVB, ATVI, BBBY, FRC, JWN and WBA are absent from that asset list.
- Alpaca still returns those symbols when requested directly. Fetched the 4,017 missing symbols: 3,785 returned bars. Combined, 5,442 of 5,674 (95.91%) of those delisted listed stocks have SIP daily bars; excluding 5-letter warrants/units/rights, 3,943 of 4,163 (94.72%).
- Reused tickers split when consecutive bars are more than 20 calendar days apart (BBBY old series ends 2023-05-02, new series starts 2025-08-29).
- ETFs removed using Tiingo asset type (SPY, IWM, XLK and similar were otherwise eligible).
- Universe: US listed stocks, not point-in-time S&P 500 members (`fja05680` intervals), prior close >= $5, prior 20-day average dollar volume >= $5M. About 2,200–2,900 names a year in 2016–2020. Eligible stock-days whose price series later ends before Nov 2026: 29.2% in 2016, 16.8% in 2020.
- Screens used signal dates in 2016–2020 only. 2021+ was used only to count events, not to measure returns.
- Control: equal-weight eligible universe on the same signal date, same holding window.
- Bad prints and unadjusted spin-offs: dropped signal days with |return| > 60% or volume < 1,000 shares. Examples: AQB 2017-01-09 bad print; AAN 2020-12-01 spin-off.
- Event calendars: EDGAR submissions cache, 8-K Item 2.02 (earnings) and Items 1.01, 2.01, 5.02, 7.01, 8.01. Ticker mapping uses current EDGAR tickers, so delisted earnings names are incomplete: 1,572 of 4,107 dev eligible symbols map. Alpaca corporate actions for forward splits. Wikipedia historical component changes for S&P 400 (from 2012) and S&P 600 (from Dec 2019).

## Spread assumption

SEC Collver, "A characterization of market quality for small capitalization US equities" (Sept 2014, 2013 data), https://www.sec.gov/marketstructure/research/small_cap_liquidity.pdf. Median relative quoted spreads: about 0.07%–0.24% for $1B–$5B caps, about 0.16%–0.23% for $500M–$1B caps at prices of $6–$40, and wider below $500M. Assumed quoted spread for this universe at price >= $5 and ADV >= $5M: **0.15%**. Crossing the spread once on entry and once on exit costs about one full quoted spread, **0.15% round trip**, on top of the stressed 0.10% per side (0.20% round trip). A gross excess of 0.40% therefore leaves about 0.25% after the assumed spread and 0.05% after spread plus stressed costs. No screened mean excess that is robust to its median clears 0.40% even before the spread.

## Result

**No idea passed.** Nothing is sent to Strategy Tester as a passing candidate.

## Screened and dropped

Dev excess is mean gross return minus the same-date equal-weight eligible universe. Medians are of trade-level excess.

| Family | Dev result, 2016–2020 | Why dropped |
| --- | --- | --- |
| Weekly 5-day loser reversal, bottom decile, 5-day hold | n=43,106; excess +0.197%; median −0.087% | Below 0.40%. |
| Same, 10-day hold | excess +0.343%; median −0.088% | Below 0.40%. |
| Weekly reversal, ADV $20–100M | excess +0.326%; median 0.000% | Below 0.40%. |
| 20-day losers, bottom decile, weekly, 5-day hold | n=42,881; excess +0.328%; median +0.007% | Below 0.40%. |
| 20-day losers, bottom decile, weekly, 10-day hold | n=42,881 dev, 106,892 events 2016+; excess +0.522%; median +0.062%; winsorized 1/99 +0.409%; ex-2020 +0.451%; top 1% of trades contribute more than the total excess | Closest near-miss. Mean clears 0.40% before spread, but the typical trade is flat and the mean is right-tail driven. After a 0.15% spread the mean is about +0.37%. Overlaps the skipped short-term reversal after extreme drops. Not passed. |
| Daily losers, bottom 5%, next day | excess −0.022% | No edge. |
| Daily losers, bottom 5%, 5-day hold | excess +0.125%; median −0.168% | Below 0.40%. |
| Drop of 7–30% in one day, 5-day hold | excess +0.188%; median −0.318% | Below 0.40%; overlaps skipped extreme-drop reversal. |
| Same, low relative volume | excess +0.306%; median −0.234% | Below 0.40%. |
| High-MAX weekly losers, 5-day hold | excess −0.035% | No edge. PWB replication of Chen et al. 2025: −0.38%/yr, Sharpe 0.13, 2004–2026. https://paperswithbacktest.com/strategies/maxing-out-short-term-reversals-in-weekly-stock-returns |
| Volume shock up (rvol >= 3 and return >= +5%), 5-day | excess −0.242% | Negative. Abnormal-volume premium failed PWB replication. https://paperswithbacktest.com/strategies/abnormal-trading-volume-and-the-cross-section-of-stock-returns |
| Volume shock down (rvol >= 3 and return <= −5%), 5-day | excess +0.019% | No edge. |
| Gap down −4% to −30%, open to close | excess +0.222%; median +0.403% | Mean below 0.40%. Overlaps failed Study 2 gap-down fade. |
| Gap up >= +5%, open to close | excess −0.279% | Negative; overlaps failed gap studies. |
| Gap up >= +5% with high volume, 5-day from close | excess −0.782% | Negative; overlaps #451. |
| Intraday drop <= −5%, hold overnight | excess +0.002% | No edge. |
| Intraday gain >= +5%, hold overnight | excess +0.189%; median −0.006% | Below 0.40%. |
| Turn of month, lower- vs higher-ADV half, 3-day | excess −0.013% / +0.013% | No cross-sectional edge. SPY turn of month already failed. |
| Earnings reaction (8-K Item 2.02), top 20% EAR, 1–10 days | best: +10 days excess +0.235%, median −0.108%; 5 days +0.011% | Below 0.40%. Prior screens already skipped earnings-gap continuation and small-cap PEAD. |
| Earnings reaction, bottom 20% EAR, long, 3–10 days | excess −0.037% to +0.040% | No edge. |
| Pre-earnings run-up, 5 and 10 sessions before reaction day | excess +0.240% and +0.287% | Below 0.40%. Pre-earnings run-up already skipped. |
| 8-K Item 1.01, 2.01, 7.01, 8.01, 5.02, top or bottom 20% reaction day, 1–10 days | Most excesses negative. 8.01 bottom 20%, +10 days: excess +0.824%, median −0.386%, 2020 +2.442%. 5.02 bottom 20%, +10 days: excess +0.467%, median +0.011%. | Tail-driven or below 0.40%. Not credible. |
| S&P 400/600 additions, windows around the Wikipedia change date | T−10 to T−1 excess +0.671%, median −0.287%, t=0.25; T−5 to T−1 excess −0.187%; T+1 to T+10 excess −0.113%. Dev eligible events 201–249. | Mean unstable, median negative, not significant. Index deletion reversal already failed. |
| Forward split run-up, liquid non-S&P 500 | 130 eligible splits in 2016+ (53 in 2016–2020) | Below 150 trades. Already dropped at 72 S&P 500 events. |
| Short interest / borrow | Not re-screened on prices | Area 8 (2026-12-25): FINRA short-volume 5-day spread −0.27%; listed short interest not free from 2016; days-to-cover faded. |
| Overnight vs intraday plain, gap fills, unlabeled gap-ups | Already failed or dropped | Not resent. |
| Large-cap momentum: Absolute Strength Momentum; Learning-to-Rank momentum | Tester FAIL #456 and #458 | Dropped from the live queue. |

## MDE

Tester defines MDE IR = 2.80 / sqrt(N independent clusters). Weekly 2016–2020 has 257 weeks: 2.80/sqrt(257) = 0.175. Daily clusters are about 1,250: about 0.079. Both are below 0.8, so power is not the reason these fail. The failure is the excess versus the same-universe control.

## Near-misses

1. 20-day loser reversal, 10-day hold: mean excess +0.522%, median +0.062%.
2. S&P 400/600 addition run-up, T−10 to T−1: mean excess +0.671%, median −0.287%, t=0.25.
3. Weekly 5-day reversal, 10-day hold: mean excess +0.343%.
