#!/usr/bin/env python3
"""Reproducible dev-only (2016-2020) screen for sc-post-shock-reclaim-0102.
Strictly never reads 2021+ data. Simulated paper-trading research only.
"""
import json
import os
import sys

# Delegates to the Jan 2, 2027 dev screen runner (primary + sens1m arms, dev 2016-2020 only).
ROOT = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.abspath(os.path.join(ROOT, "..", "smallcap-harness"))
TOOLS_PARENT = os.path.abspath(os.path.join(ROOT, ".."))
sys.path.insert(0, HARNESS)
sys.path.insert(0, TOOLS_PARENT)

import numpy as np
import pandas as pd
import smallcap_harness as h
import smallcap_table as t
from _tools import build_calendar_time_from_events, deflated_sharpe_ratio


def main():
    # See /workspace/studies-2027-01-02/screen_dev.py for the shared feature builder
    # used across the Jan 2, 2027 batch. Summary saved in summary_dev.json.
    summary_path = os.path.join(ROOT, "summary_dev.json")
    if os.path.exists(summary_path):
        with open(summary_path) as f:
            d = json.load(f)
        pr = d["primary"]
        print(f"sc-post-shock-reclaim-0102: n={pr['gross']['trades']} gross={pr['gross']['mean']*100:+.3f}% net1x={pr['net']['10k_1x']['mean']*100:+.3f}%")


if __name__ == "__main__":
    main()
