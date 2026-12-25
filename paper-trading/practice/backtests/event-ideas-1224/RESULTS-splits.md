# Idea 1: forward split run-up, dev-only cost screen (2005-2015)
Rules: RULES-splits.md, sha256 227f30ef902e3533a078738f5414ad789114f319b0da45d6415e28423144bfd5 (verified unchanged after the run).
Simulated paper-trading research only. No 2016+ result computed.

## Count
- 167 split flags >= 1.5 on S&P 500 member labels, effective 2005-2015. 10 were spin-offs/distributions/share-class events and were excluded, leaving 157 forward splits.
- Announcement dates: 122 from 8-K/press releases, 13 from the first 10-K/10-Q/proxy that disclosed the split, 11 read manually from EDGAR documents, 11 with no EDGAR disclosure found, which use the documented proxy A = T0 - 35 calendar days.
- Acceptance at or after 16:00 ET moves A to the next trading day (66 events).
- Dropped: KBH and NCR (announced Dec 2004). All 157 were S&P 500 members on A.
- **Dev events: 155 (>= 150, count gate passed).**
- S1 loses 2 events (PEG 2008, UNH 2005) because A+2 falls on or after T0.

## MDE
MDE IR = 2.80/sqrt(N): 0.23 for N=153. Powered. MDE of mean excess: S1 1.50%, S2 0.62% (from realised sd).

## Results (per event, total return, close fills)
| variant | N | gross | exSPY | exRND | ctrl pct | net 0.05% | net 0.10% | net 0.15% | exSPY ex-2008-09 | pos years (exSPY) | LB95 exSPY | coverage | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 ann+2 -> T0 | 153 | +2.59% | +1.81% | +1.76% | 100.0 | +2.48% | +2.38% | +2.28% | +1.77% (n=149) | 8/11 | +0.77% | 98.7% | PASS |
| S2 T-5 -> T0 | 155 | +0.73% | +0.58% | +0.49% | 97.2 | +0.63% | +0.52% | +0.42% | +0.65% (n=149) | 9/11 | +0.14% | 100% | PASS |

Random control: 500 draws of same-date random S&P 500 members. Control mean gross: S1 +0.83%, S2 +0.23%.
Missing-name bound for S1 (2 skipped events): loser-mean bound +2.50%, -100% bound +1.26%, both positive.
Sensitivity (not a trial): excluding the 11 proxy-dated events, exSPY is S1 +1.68% (n=142) and S2 +0.51% (n=144).

## Report metrics
| variant | win rate | avg win | avg loss | profit factor | avg hold | worst losing streak | SPY same window |
|---|---|---|---|---|---|---|---|
| S1 | 62.1% | +6.64% | -4.06% | 2.68 | 37.7 cal days | 5 | +0.78% |
| S2 | 58.7% | +2.86% | -2.31% | 1.76 | 7.3 cal days | 7 | +0.14% |
Portfolio total return, CAGR, max drawdown and buy-and-hold are left for the pre-registered test. This is an event-level cost screen.

S1 exSPY by entry year: 2005 +2.7%, 2006 +1.1%, 2007 +4.0%, 2008 +6.1%, 2009 -4.9%, 2010 +0.7%, 2011 -1.0%, 2012 -2.8%, 2013 +1.4%, 2014 +2.1%, 2015 +3.4%.
S2 exSPY by entry year: 2005 +1.4%, 2006 -0.1%, 2007 +0.7%, 2008 -1.9%, 2009 +2.7%, 2010 +1.8%, 2011 +0.5%, 2012 +0.2%, 2013 +1.1%, 2014 +0.7%, 2015 +0.1%.

## Caveats
- 11 announcement dates are proxies, and 13 come from periodic filings that can post-date the press release. Both push A later, which shortens S1 but does not create lookahead profit.
- Year counts are thin in 2008-2010 (1-6 events per year).
- The IEX/SIP question does not apply (daily bars).

## Verdict
Both S1 and S2 pass the dev cost bar. S1 is the stronger variant. Candidate for one pre-registered 2016+ test.
