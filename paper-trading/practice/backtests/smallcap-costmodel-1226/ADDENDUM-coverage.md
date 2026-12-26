# Addendum: delisted-name coverage review (smallcap-costmodel-1226)

Written Sat Dec 26, 2026 (ET). Data and coverage work only: no strategy returns were computed. Data stays on the box under `/workspace/smallcap-universe/` (review files in `cov_review/`) and is not committed. The frozen PREREG.md is unchanged.

## 1. Conditions recorded here (approved for all small-cap studies)
- Primary eligibility: prior close >= $5 and prior 20-day median dollar volume >= $5M. Dollar volume >= $1M is a sensitivity arm only and cannot rescue a failed primary result (no-rescue). This supersedes PREREG.md section 5, which named $1M as the default; PREREG.md itself is left unedited.
- Every study reports the $10,000-per-order line as primary, with the 2x stress line (Stress B) shown alongside.
- Every study tags any dev year whose delisted coverage is under 90%, so results are not read as survivor-only.
- The cost model is frozen as written in PREREG.md and must not be recalibrated, even though it charges liquid names more than the quoted spread.

## 2. Review of the unmatched delisted entries
Cross-check list: an independent list of delisted listed stocks, 2016+. Of 3,920 entries not labelled warrant, unit, right, note, preferred or ADR, 3,024 matched a common-stock episode in the universe (77.1%). The 896 unmatched entries were classified from directory snapshots (including dash variants such as BRK-B for BRKB), SEC fails-to-deliver descriptions, symbol suffixes, Alpaca asset records and Alpaca bars.

| class of unmatched entry | n | real listed common stock? |
|---|---|---|
| Units, incl. SPAC units written with a U suffix and LP common units | 342 | no |
| Already in the universe as common; missed only by the +/-120-day match window because the list end date lags the last trade | 112 | yes, already covered |
| Warrants | 80 | no |
| When-issued / when-distributed symbols (5th letter V) | 60 | no |
| No fails-to-deliver or directory evidence in the listing period (older issuer on the same symbol, notes, preferreds, or unverifiable) | 51 | not shown |
| Bankruptcy Q symbols whose base ticker is a common episode in the universe | 35 | duplicate alias |
| ADRs | 18 | no |
| Rights / contingent value rights | 16 | no |
| Notes / bonds | 15 | no |
| Preferreds | 11 | no |
| Partnership LP units | 5 | no |
| Test securities, ETFs | 4 | no |
| Symbol reused by another issuer | 1 | no |
| **Real misses: fails-to-deliver shows common, no directory match (mostly NYSE names)** | **96** | **yes** |
| **Real misses: directory shows common, no fails-to-deliver episode** | **15** | **yes** |
| **Real misses: class-share symbol format (BRKB vs BRK-B, BFA vs BF-A, etc.)** | **9** | **yes** |
| **Real misses: bankruptcy Q symbol whose base ticker is missing or not classified common** | **26** | **yes** |
| Total unmatched | 896 | 146 real misses |

Spot check: a random 50 of the 896 (seed 20261226) were read by hand against the directory snapshots and fails-to-deliver descriptions. All 50 agreed with the automated class.

Adding the misses back: 146 real misses were added to the review universe on the box. 63 of the 196 symbols requested from Alpaca for the first time returned bars; most NYSE misses and almost all bankruptcy-base misses returned none. Class shares are matched to bars under their dash form (BF-A, BRK-B).

## 3. Delisted coverage by year
Denominator: real listed common stocks on the independent delisted list that ended in that year (matched common entries, window-missed common entries, and the 146 real misses; 3,282 entries). Bankruptcy Q aliases whose base ticker is already in the universe are excluded as duplicates.
- "Near end": at least one Alpaca bar with volume from 60 days before to 5 days after the list end date (same test as the earlier cross-check).
- "Has history": at least one Alpaca bar during the listing. Many list end dates lag the last trade by 2-5 months (for example 2022-09-08 and 2022-09-16), so "near end" understates coverage, most visibly in 2022.
- Eligible: median close >= $5 and median daily dollar volume over the last 20 bars of the listing, at >= $5M (primary) or >= $1M (sensitivity).
- Lower bound: bars-screened eligible names plus real delistings with no Alpaca bars at all whose fails-to-deliver price is >= $5 or unknown, counted as eligible and uncovered.

| year | real delistings | all, near end | all, has history | primary $5M, near end | primary $5M, has history | primary $5M lower bound (near / history) | $1M, near end | $1M, has history | $1M lower bound (near / history) | dev flag |
|---|---|---|---|---|---|---|---|---|---|---|
| 2016 | 258 | 89.1% | 89.5% | 106: 100.0% | 100.0% | 126: 84.1% / 84.1% | 138: 100.0% | 100.0% | 158: 87.3% / 87.3% | FLAG |
| 2017 | 331 | 80.7% | 88.5% | 117: 90.6% | 100.0% | 149: 71.1% / 78.5% | 166: 91.0% | 100.0% | 198: 76.3% / 83.8% | FLAG |
| 2018 | 338 | 84.9% | 89.1% | 136: 97.8% | 100.0% | 157: 84.7% / 86.6% | 180: 97.2% | 100.0% | 201: 87.1% / 89.6% | FLAG |
| 2019 | 231 | 86.6% | 88.7% | 94: 100.0% | 100.0% | 113: 83.2% / 83.2% | 130: 100.0% | 100.0% | 149: 87.2% / 87.2% | FLAG |
| 2020 | 210 | 91.9% | 95.7% | 89: 100.0% | 100.0% | 97: 91.8% / 91.8% | 110: 100.0% | 100.0% | 118: 93.2% / 93.2% | ok |
| 2021 | 285 | 93.3% | 95.8% | 124: 99.2% | 100.0% | 134: 91.8% / 92.5% | 198: 99.0% | 100.0% | 208: 94.2% / 95.2% | info |
| 2022 | 412 | 90.5% | 97.8% | 114: 82.5% | 100.0% | 123: 76.4% / 92.7% | 170: 86.5% | 100.0% | 179: 82.1% / 95.0% | info |
| 2023 | 459 | 96.5% | 98.7% | 112: 98.2% | 100.0% | 116: 94.8% / 96.6% | 143: 97.9% | 100.0% | 146: 95.2% / 97.3% | info |
| 2024 | 321 | 96.6% | 98.1% | 91: 97.8% | 100.0% | 94: 94.7% / 96.8% | 110: 98.2% | 100.0% | 113: 95.6% / 97.3% | info |
| 2025 | 291 | 98.6% | 99.7% | 127: 100.0% | 100.0% | 128: 99.2% / 99.2% | 149: 100.0% | 100.0% | 150: 99.3% / 99.3% | info |
| 2026 | 146 | 87.7% | 95.2% | 64: 96.9% | 100.0% | 68: 91.2% / 94.1% | 76: 96.1% | 100.0% | 80: 91.2% / 95.0% | info |

Counts before the colon are denominators.

## 4. Flagged dev years
- Overall delisted coverage is under 90% in every dev year 2016-2019 (near end 80.7%-89.1%; has history 88.5%-89.5%). 2020 is 91.9%.
- Among eligible names that have bars, primary $5M coverage is at least 90.6% in every dev year on the near-end test, and 100% on has-history.
- On the conservative lower bound, primary $5M coverage is under 90% in 2016 (84.1%), 2017 (71.1%), 2018 (84.7%) and 2019 (83.2%); $1M is under 90% in the same four years. The gap is real misses, mostly NYSE names and bankruptcy cases, for which Alpaca has no bars.
- Studies using dev 2016-2020 must tag 2016, 2017, 2018 and 2019 as under 90% delisted coverage. Treat results in those years as possibly tilted toward survivors, and report them with and without those years only as a diagnostic, not as a new selection rule.
- Info: 2026 overall near-end coverage is 87.7% (has history 95.2%); 2022 eligible near-end coverage is 82.5% at $5M, but 100% has history, because of lagging list end dates.

## 5. Limits
- The independent delisted list is itself incomplete, so this is coverage against that list, not against all delistings.
- 51 unmatched entries have no evidence either way and are left out of the denominator.
- Eligibility for names without bars uses fails-to-deliver price only; dollar volume is unknown, so the lower bound assumes they could have been eligible.
