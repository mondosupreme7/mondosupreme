#!/usr/bin/env python3
"""Dev-only pre-registration screen (2016-2020) — simulated paper-trading research only.
Test window (2021+) is never loaded or touched.
"""
from __future__ import annotations
import json, os, sys
from pathlib import Path
import numpy as np
import pandas as pd

HARNESS_DIR = Path(__file__).resolve().parent.parent / "smallcap-harness"
sys.path.insert(0, str(HARNESS_DIR))
import smallcap_harness as h
import smallcap_table as t

def non_overlap_block_stats(trades: pd.DataFrame, cal: np.ndarray, hold_days: int, n_boot: int = 2000, seed: int = 42):
    """Non-overlapping calendar-block bootstrap LB95 for overlapping multi-day holds."""
    if len(trades) == 0:
        return {"n_blocks": 0, "block_mde_ir": None, "block_mean_net10k": None, "block_lb95_net10k": None}
    cal_s = pd.Series(np.arange(len(cal)), index=pd.to_datetime(cal))
    b_idx = pd.to_datetime(trades["date"]).map(cal_s) // hold_days
    blk_means = trades.groupby(b_idx)["net_10k_1x"].mean().dropna().to_numpy()
    n_b = len(blk_means)
    rng = np.random.default_rng(seed)
    boots = rng.choice(blk_means, size=(n_boot, n_b), replace=True).mean(axis=1)
    return {
        "n_blocks": int(n_b),
        "n_cal_blocks": int(max(1, len(cal) // hold_days)),
        "block_mde_ir": float(h.mde_ir(max(1, len(cal) // hold_days))),
        "block_mean_net10k": float(np.mean(blk_means)),
        "block_lb95_net10k": float(np.percentile(boots, 5)),
    }

def build_signals(T: pd.DataFrame, arm_col: str = "eligible_5m") -> pd.DataFrame:
    T = T[~T.is_spy].sort_values(["ep", "date"]).reset_index(drop=True)
    g = T.groupby("ep", sort=False)
    T["ret1"] = T["a_close"] / g["a_close"].shift(1) - 1.0
    T["ret3"] = T["a_close"] / g["a_close"].shift(3) - 1.0
    T["ret60"] = T["a_close"] / g["a_close"].shift(60) - 1.0
    T["sma100"] = g["a_close"].transform(lambda s: s.rolling(100, min_periods=80).mean())
    T["a_close_m3"] = g["a_close"].shift(3)
    T["sma100_m3"] = g["sma100"].shift(3)
    T["ret60_m3"] = g["ret60"].shift(3)
    T["min_ret1_3d"] = g["ret1"].transform(lambda s: s.rolling(3, min_periods=3).min())
    m = (
        T[arm_col].fillna(False)
        & T["a_close_m3"].notna() & T["sma100_m3"].notna() & (T["a_close_m3"] > T["sma100_m3"])
        & T["ret60_m3"].notna() & (T["ret60_m3"] > 0)
        & T["ret3"].notna() & (T["ret3"] <= -0.05) & (T["ret3"] >= -0.15)
        & T["min_ret1_3d"].notna() & (T["min_ret1_3d"] > -0.12)
        & T["prior_cs20_half"].notna() & (T["prior_cs20_half"] <= 0.01)
    )
    sig = T.loc[m, ["date", "symbol"]].copy()
    sig["side"] = "long"; sig["entry"] = "close"; sig["exit"] = "hold"; sig["hold_days"] = 5
    return sig

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        raise SystemExit("REFUSED: sc-uptrend-pb-1228 failed the dev pre-registration cost/excess screen (SKIP). Test window 2021+ is locked and untouched.")
    T = t.load_table("dev", drop_sp500=True)
    panel = h.load_panel("dev")
    sig_p = build_signals(T, "eligible_5m")
    res_p, tr_p = h.run_study(panel, sig_p, arm="primary", n_seeds=200, r_equiv=0.03, label="sc-uptrend-pb-1228 (primary)")
    blk_p = non_overlap_block_stats(tr_p, panel.cal, 5)
    sig_s = build_signals(T, "eligible_1m")
    res_s, tr_s = h.run_study(panel, sig_s, arm="sens1m", n_seeds=200, r_equiv=0.03, label="sc-uptrend-pb-1228 (sens1m, no-rescue)")
    blk_s = non_overlap_block_stats(tr_s, panel.cal, 5)
    out = {
        "study": "sc-uptrend-pb-1228",
        "window": "dev",
        "costmodel_sha256": h.costmodel_sha256(),
        "primary": res_p,
        "primary_block": blk_p,
        "sens1m": res_s,
        "sens1m_block": blk_s,
    }
    Path(__file__).resolve().parent.joinpath("summary_dev.json").write_text(json.dumps(out, indent=2, default=str))
    print(h.summary_markdown(res_p))
    print("PRIMARY BLOCK:", json.dumps(blk_p))
    print(h.summary_markdown(res_s))
    print("SENS1M BLOCK:", json.dumps(blk_s))

if __name__ == "__main__":
    main()
