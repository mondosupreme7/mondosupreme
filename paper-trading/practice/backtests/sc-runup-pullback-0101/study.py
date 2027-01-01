#!/usr/bin/env python3
"""Dev-only SKIP screen: Non-S&P 500 Post-Catalyst Surge First-Red-Day Continuation (sc-runup-pullback-0101).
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
    prev_close = g["a_close"].shift(1)
    T["ret1"] = T["a_close"] / prev_close - 1.0
    T["ret1_prev"] = g["ret1"].shift(1)
    T["ret5_prev"] = (T["a_close"] / g["a_close"].shift(5) - 1.0).groupby(T["ep"]).shift(1)
    T["a_close_lag6"] = g["a_close"].shift(6)
    T["a_close_lag1"] = prev_close
    T["dv_mean5_prev"] = g["dollar_volume"].transform(lambda s: s.shift(1).rolling(5, min_periods=5).mean())
    T["adv20_lag5"] = g["prior_adv20"].shift(5)
    midpoint = 0.5 * (T["a_close_lag6"] + T["a_close_lag1"])
    m = (
        T["eligible_5m"].fillna(False)
        & T["ret5_prev"].notna() & (T["ret5_prev"] >= 0.25) & (T["ret5_prev"] <= 1.50)
        & T["dv_mean5_prev"].notna() & T["adv20_lag5"].notna() & (T["adv20_lag5"] > 0)
        & (T["dv_mean5_prev"] >= 2.0 * T["adv20_lag5"])
        & T["ret1_prev"].notna() & (T["ret1_prev"] > 0)
        & T["ret1"].notna() & (T["ret1"] >= -0.12) & (T["ret1"] <= -0.03)
        & midpoint.notna() & (T["a_close"] >= midpoint)
    )
    cands = T.loc[m, ["date", "symbol"]].copy()
    cands["side"], cands["entry"], cands["exit"], cands["hold_days"] = "long", "close", "hold", 20
    res, _ = h.run_study(panel, cands, arm="primary", n_seeds=200, label="sc-runup-pullback-0101")
    mde = h.mde_pretest(panel, n_signal_days=63)
    print(h.summary_markdown(res))
    with open(os.path.join(HERE, "summary_dev.json"), "w") as f:
        json.dump({"res": res, "mde": mde}, f, indent=2, default=str)

if __name__ == "__main__":
    main()
