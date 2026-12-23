# Roll QA, Study A trend-following (dev 2001-01..2015-12, price data only)
Written Tue 2026-12-22 (ET). Price and volume data only. No strategy returns, signals or backtests were run. The loader drops every row dated 2016-01-01 or later, so no 2016+ prices were read beyond the earlier coverage check. No 2016+ rolls were built.
Rule: as locked in PREREG.md section 5 (exchange roll calendar + gap detection on the futures-minus-reference basis, volume-switch confirmation for ZN, ZB and the grains). Source: Yahoo v8 chart API, direct HTTP.

## Gate
STOP if more than 10% of rolls cannot be identified, overall or in 2001-04.
**Result: 96.80% identified overall (1,271 of 1,313). 95.68% identified in 2001-04 (332 of 347). Unidentified 3.20% overall and 4.32% in 2001-04. The gate PASSES. No STOP.**

## Per symbol (16-market universe)
| Symbol | Rolls | Identified | Identified % | 2001-04 rolls | 2001-04 identified % | Price gap | Volume switch | Calendar (gap below detection) | Not identified | Strict % (gap or volume only) |
|---|---|---|---|---|---|---|---|---|---|---|
| ES | 60 | 60 | 100.00 | 16 | 100.00 | 38 | 0 | 22 | 0 | 63.3 |
| NQ | 60 | 60 | 100.00 | 16 | 100.00 | 28 | 0 | 32 | 0 | 46.7 |
| YM | 55 | 51 | 92.73 | 11 | 100.00 | 16 | 0 | 35 | 4 | 29.1 |
| ZN | 60 | 59 | 98.33 | 16 | 100.00 | 44 | 15 | 0 | 1 | 98.3 |
| ZB | 60 | 60 | 100.00 | 16 | 100.00 | 26 | 34 | 0 | 0 | 100.0 |
| CL | 179 | 179 | 100.00 | 48 | 100.00 | 0 | 0 | 179 | 0 | 0.0 |
| NG | 179 | 178 | 99.44 | 48 | 97.92 | 0 | 0 | 178 | 1 | 0.0 |
| GC | 75 | 67 | 89.33 | 20 | 85.00 | 9 | 0 | 58 | 8 | 12.0 |
| SI | 75 | 66 | 88.00 | 20 | 90.00 | 9 | 0 | 57 | 9 | 12.0 |
| HG | 75 | 70 | 93.33 | 20 | 85.00 | 5 | 0 | 65 | 5 | 6.7 |
| ZC | 75 | 75 | 100.00 | 20 | 100.00 | 22 | 37 | 16 | 0 | 78.7 |
| ZS | 105 | 103 | 98.10 | 28 | 100.00 | 28 | 59 | 16 | 2 | 82.9 |
| ZW | 75 | 75 | 100.00 | 20 | 100.00 | 23 | 48 | 4 | 0 | 94.7 |
| 6E | 60 | 55 | 91.67 | 16 | 81.25 | 16 | 0 | 39 | 5 | 26.7 |
| 6J | 60 | 58 | 96.67 | 16 | 100.00 | 19 | 0 | 39 | 2 | 31.7 |
| 6B | 60 | 55 | 91.67 | 16 | 81.25 | 11 | 0 | 44 | 5 | 18.3 |
| **All 16** | **1,313** | **1,271** | **96.80** | **347** | **95.68** | **294** | **193** | **784** | **42** | **37.1** |

2001-04 strict rate (price gap or volume switch only): 37.5%.

## Caveat on the headline rate
A roll counts as identified when a price gap or volume switch is found near the calendar date, or when no detectable gap and no displaced large jump exists, in which case the calendar date is accepted. Only 37.1% of dev rolls were positively confirmed by a gap or volume switch. CL and NG have none: their references (HO, RB, CL) roll on their own calendars, so the basis is too noisy to show the splice. The gate therefore mostly confirms that no large jump sits away from the calendar. It does not prove that each individual roll was observed. The strict rate is reported for transparency and is not the gate.

## Sensitivity
Using the sibling-futures fallback references instead of the primary references: 95.28% identified overall, 94.52% in 2001-04. Still passes.

## Not identified (42 rolls, all "jump displaced from calendar")
YM 4 (2008-09, 2011-09, 2013-09, 2015-09), ZN 1, NG 1 (2001-01), GC 8, SI 9, HG 5, ZS 2, 6E 5, 6J 2, 6B 5. Full rows are in rolls_dev_log.csv.

## Excluded markets
RTY, PL and ZT are excluded. ZF is excluded: Yahoo ZF=F switches on the first session after quarter end rather than on the exchange Treasury roll, its delivery-month volume is thin, its delivery-month beta to ZN weakens from 2009, and it duplicates ZN. ZF rows are not in rolls_dev.csv.

## Files
- rolls_dev.csv: symbol, expected_roll_date, detected_date, gap_pct, identified (1,313 rows).
- rolls_dev_log.csv: the same plus method and reference.
