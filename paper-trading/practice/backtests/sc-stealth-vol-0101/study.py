#!/usr/bin/env python3
"""Dev-only SKIP screen: Non-S&P 500 Quiet Volume-Shock Accumulation Drift (sc-stealth-vol-0101).
Strictly dev 2016-2020 only; never unlocks 2021+ test window. Simulated paper-trading research only.
"""
import json, os, sys
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.abspath(os.path.join(HERE, "..", "smallcap-harness"))
sys.path.insert(0, HARNESS)
import smallcap_harness as h
import smallcap_table as t

def main():
    panel = h.load_panel("dev")
    T = t.load_table("dev", drop_sp500=True)
    T = T[~T["is_spy"]].sort_values(["ep", "date"]).reset_index(drop=True)
    g = T.groupby("ep", sort=False)
    T["ret1"] = T["a_close"] / g["a_close"].shift(1) - 1.0
    T["ret5"] = T["a_close"] / g["a_close"].shift(5) - 1.0
    m = (
        T["eligible_5m"].fillna(False)
        & T["prior_adv20"].notna() & (T["prior_adv20"] > 0)
        & (T["dollar_volume"] >= 4.0 * T["prior_adv20"])
        & T["ret1"].notna() & (T["ret1"].abs() <= 0.02)
        & (T["a_close"] >= T["a_open"])
        & T["ret5"].notna() & (T["ret5"].abs() <= 0.15)
    )
    cands = T.loc[m, ["date", "symbol"]].copy()
    cands["side"], cands["entry"], cands["exit"], cands["hold_days"] = "long", "close", "hold", 40
    res, _ = h.run_study(panel, cands, arm="primary", n_seeds=200, label="sc-stealth-vol-0101")
    mde = h.mde_pretest(panel, n_signal_days=31)
    print(h.summary_markdown(res))
    with open(os.path.join(HERE, "summary_dev.json"), "w") as f:
        json.dump({"res": res, "mde": mde}, f, indent=2, default=str)

if __name__ == "__main__":
    main()
