# RESULTS: R&D intensity quintile, coverage and MDE check

**Verdict: SKIP.** No strategy returns were computed. 2016+ was not touched.

- Real dev coverage (usable point-in-time R&D/revenue, filed < rebalance): 2005-2015 **50.66%**; 2009-2015 **79.59%**; 2010-2015 92.81%; 2011-2015 98.04%. By June rebalance: 2005-2008 0%, 2009 0.2%, 2010 66.6%, 2011 94.8%, 2012 98.8%, 2013 98.4%, 2014 99.0%, 2015 99.2%.
- XBRL companyfacts annual facts start with filings on 2009-05-29.
- Pre-2009 source: EDGAR full-text 10-K/20-F filings exist for 96-99% of members at the 2005-2009 June rebalances, but values were not parsed. Not used.
- MDE IR: 2005-2015 (11 periods) 0.845; 2009-2015 (7) 1.06; 2010-2015 (6) 1.14; 2011-2015 (5) 1.25. MDE vs QQQ about 7.7%/yr (11 periods) to 13.9%/yr (5 periods), against a +0.40% bar. Underpowered in every window.
- Per-variant net excess vs QQQ and vs random, LB95: not computed (SKIP before any run).
- Missing-CIK loser bound: not computed (SKIP before any run).
- Data-rule conflict: none after the scope clarification (only paid pre-2016 delisted data is banned).

Details: SKIP.md. Reproduction: study.py (reads box-only local data; not included here).
