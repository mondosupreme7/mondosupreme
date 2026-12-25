# VRP_range SPY/BIL timing: dev screen (1990-2015)

Simulated paper-trading research only. Dev window 1990-2015. No 2016+ price or return was loaded or computed.
RULES.md was frozen and hashed before any strategy return. sha256: c6e34e13d23c916b91bc30fab850ac12de7cd3fb9b6b453f5c51375499462f14

## Verdict: FAIL on dev, and a 2016+ test would be underpowered

- The primary arm (A1: VRP_range, expanding median, overlapping 3-month tranches) beat the equal-exposure SPY/cash mix by +0.305% per trade at 0.05%/side, below the 0.40% bar.
- Its month-clustered LB95 was -0.243%, which is not above 0.
- It stayed positive at 0.10%/side (+0.279%) and in 3 of 5 five-year subperiods.
- The dev MDE was 0.55 IR. The MDE for a 2016-01..2026-11 test is 0.85 IR, above 0.8.
- Duplicate check: not a duplicate. Correlation with VIX/VIX3M was -0.14 Pearson (-0.31 Spearman), and with inverse 63-day realized vol -0.40 Pearson (-0.56 Spearman).
- A3, A5 and A6 met the four numeric dev checks, but they cannot rescue the pre-declared primary arm. All three trail SPY buy-and-hold and are negative in 2013-2015. None is proposed for a test.

Details are in RESULTS.md. This folder holds summaries only: no raw data and no price data.
