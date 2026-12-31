#!/usr/bin/env python3
"""Dev-only (2016-2020) SKIP screen: sc-52w-volshock-1231. Test window never loaded."""
import json, os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "smallcap-harness")))
import smallcap_harness as h
import smallcap_table as t

def main():
    T = t.load_table("dev", drop_sp500=True)
    T = T[~T.is_spy].sort_values(["ep", "date"]).reset_index(drop=True)
    panel = h.load_panel("dev")
    g = T.groupby("ep", sort=False)
    T["ret1"] = T["a_close"] / g["a_close"].shift(1) - 1.0
    T["max252_prev"] = g["a_close"].transform(lambda s: s.shift(1).rolling(252, min_periods=200).max())
    rng = (T["high"] - T["low"]).replace(0, np.nan)
    T["close_pos"] = ((T["close"] - T["low"]) / rng).fillna(1.0)
    m = (
        T["max252_prev"].notna() & (T["a_close"] > T["max252_prev"])
        & T["ret1"].notna() & (T["ret1"] >= 0.05) & (T["ret1"].abs() <= 0.60)
        & (T["close_pos"] >= 0.70)
        & T["prior_adv20"].notna() & (T["dollar_volume"] >= 3.0 * T["prior_adv20"])
    )
    out = {}
    for arm, col in [("primary", "eligible_5m"), ("sens1m", "eligible_1m")]:
        sig = T.loc[T[col].fillna(False) & m, ["date", "symbol"]].copy()
        sig["side"] = "long"; sig["entry"] = "close"; sig["exit"] = "hold"; sig["hold_days"] = 40
        res, _ = h.run_study(panel, sig, arm=arm, n_seeds=200, r_equiv=0.05, label=f"sc-52w-volshock-1231_{arm}")
        out[arm] = res
    with open(os.path.join(HERE, "summary_dev.json"), "w") as f:
        json.dump(out, f, indent=2, default=str)

if __name__ == "__main__":
    main()
