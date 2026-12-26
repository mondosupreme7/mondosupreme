#!/usr/bin/env python3
"""R&D intensity coverage and MDE check (SKIP record). Computes no strategy returns.

Reads box-only local inputs (not committed):
  /workspace/survfree-data/members.parquet, prices.parquet
  /workspace/prereg-struct-counts/companyfacts.zip
  SEC cik-lookup-data.txt, EDGAR full index form.idx 2003-2009 (downloaded with a generic User-Agent)
Pipeline used, in order: members.py, extract_names.py, cikmap.py, subtick.py, cand.py,
extract_facts.py, extract_any.py, extract_rev2.py, assign.py, cov5.py, cov6.py, pre2009.py,
pre2009cov.py, mde.py. This file summarises their outputs.
"""
import json, os
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = "/workspace/rd-intensity-1226"

def main():
    cov = pd.read_csv(os.path.join(WORK, "data", "cov_final.csv"))
    t = cov.groupby("reb_year").agg(members=("label", "size"), usable=("rev2", "mean"),
                                    std_tags=("std2", "mean"), xbrl_filing_ub=("ub_any", "mean"),
                                    text_10k_ub=("txt_ub", "mean"))
    print((t * [1, 100, 100, 100, 100]).round(2).to_string())
    for a, b in [(2005, 2015), (2009, 2015), (2010, 2015), (2011, 2015)]:
        s = cov[(cov.reb_year >= a) & (cov.reb_year <= b)]
        print(f"{a}-{b}: usable {100 * s.rev2.mean():.2f}%  n={len(s)}")
    with open(os.path.join(WORK, "mde.json")) as fh:
        print(json.dumps(json.load(fh), indent=1))

if __name__ == "__main__":
    main()
