# Intramonth momentum cycle (Nathan, Suominen & Tasa, SSRN 6426026): dev cost screen (2005-2015)

Simulated paper-trading research only. Dev window 2005-2015. No 2016+ price or return was loaded or computed.
RULES.md was frozen and hashed before any strategy return. sha256: 63dbeabbc80fb706d7c4a191ac56f4a6df25248f5b09d6ee98c2c69a5308bc48

## Verdict: FAIL, does not advance

- The primary A1 (equal-weight long-short WML) fails, with LB95 -0.202%.
- A3 (winner-long only), the only long-only arm, fails.
- A4 (value-weighted long-short) passes the dev cost bar, but it was pre-registered only as a sensitivity check. Under the no-rescue rule it can't rescue the failed primary.
- A4's 2016+ MDE of 1.12% per window is larger than its +0.914% dev excess, so a test would be underpowered.

Details are in RESULTS.md. This folder holds summaries only: no raw data and no price data.
