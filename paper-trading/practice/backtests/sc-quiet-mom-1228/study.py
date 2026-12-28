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

def build_signals(T: pd.DataFrame, cal: np.ndarray) -> pd.DataFrame:
    T = T[~T.is_spy].sort_values(["ep", "date"]).reset_index(drop=True)
    g = T.groupby("ep", sort=False)
    T["ret_60_5"] = g["a_close"].shift(5) / g["a_close"].shift(65) - 1.0
    weekly_dates = set(pd.Series(cal).iloc[::5])
    elig = T["eligible_5m"].fillna(False)
    sub = T[elig & T["date"].isin(weekly_dates) & T["ret_60_5"].notna() & T["prior_sigma20"].notna()].copy()
    q80 = sub.groupby("date")["ret_60_5"].transform(lambda s: s.quantile(0.80))
    q50_vol = sub.groupby("date")["prior_sigma20"].transform(lambda s: s.quantile(0.50))
    sig = sub[(sub["ret_60_5"] >= q80) & (sub["prior_sigma20"] <= q50_vol)][["date", "symbol"]].copy()
    sig["side"] = "long"; sig["entry"] = "close"; sig["exit"] = "hold"; sig["hold_days"] = 40
    return sig

def build_signals_sens1m(T: pd.DataFrame, cal: np.ndarray) -> pd.DataFrame:
    T = T[~T.is_spy].sort_values(["ep", "date"]).reset_index(drop=True)
    g = T.groupby("ep", sort=False)
    T["ret_60_5"] = g["a_close"].shift(5) / g["a_close"].shift(65) - 1.0
    weekly_dates = set(pd.Series(cal).iloc[::5])
    elig = T["eligible_1m"].fillna(False)
    sub = T[elig & T["date"].isin(weekly_dates) & T["ret_60_5"].notna() & T["prior_sigma20"].notna()].copy()
    q80 = sub.groupby("date")["ret_60_5"].transform(lambda s: s.quantile(0.80))
    q50_vol = sub.groupby("date")["prior_sigma20"].transform(lambda s: s.quantile(0.50))
    sig = sub[(sub["ret_60_5"] >= q80) & (sub["prior_sigma20"] <= q50_vol)][["date", "symbol"]].copy()
    sig["side"] = "long"; sig["entry"] = "close"; sig["exit"] = "hold"; sig["hold_days"] = 40
    return sig

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        raise SystemExit("REFUSED: sc-quiet-mom-1228 failed the dev pre-registration cost/excess screen (SKIP). Test window 2021+ is locked and untouched.")
    T = t.load_table("dev", drop_sp500=True)
    panel = h.load_panel("dev")
    sig_p = build_signals(T, panel.cal)
    res_p, tr_p = h.run_study(panel, sig_p, arm="primary", n_seeds=200, r_equiv=0.05, label="sc-quiet-mom-1228 (primary)")
    blk_p = non_overlap_block_stats(tr_p, panel.cal, 40)
    sig_s = build_signals_sens1m(T, panel.cal)
    res_s, tr_s = h.run_study(panel, sig_s, arm="sens1m", n_seeds=200, r_equiv=0.05, label="sc-quiet-mom-1228 (sens1m, no-rescue)")
    blk_s = non_overlap_block_stats(tr_s, panel.cal, 40)
    out = {
        "study": "sc-quiet-mom-1228",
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
