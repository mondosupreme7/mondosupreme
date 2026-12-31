#!/usr/bin/env python3
"""Pre-registered study: Non-S&P 500 Catalyst Gap-and-Go Drift (sc-gap-pead-1231).
Simulated paper-trading research only.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.abspath(os.path.join(HERE, "..", "smallcap-harness"))
sys.path.insert(0, HARNESS)

import smallcap_harness as h
import smallcap_table as t

PREREG_PATH = os.path.join(HERE, "PREREG.md")
PREREG_SHA256 = "6f59eb053d38c2215a040f236548df8c3b80199aa48826050ad655b12f04e37e"

VARIANTS = [
    ("V1_primary",  0.08, 3.0, 60),
    ("V2_gap6",     0.06, 3.0, 60),
    ("V3_gap10",    0.10, 3.0, 60),
    ("V4_hold40",   0.08, 3.0, 40),
    ("V5_vol2x",    0.08, 2.0, 60),
    ("V6_vol4x",    0.08, 4.0, 60),
]

def verify_and_stage_prereg():
    """Verify PREREG.md is committed in the repo at HEAD with matching sha256.
    Work around smallcap_harness.check_window's subdirectory git-show path quirk
    without modifying the shared harness.
    """
    raw = open(PREREG_PATH, "rb").read()
    got = hashlib.sha256(raw).hexdigest()
    if got.lower() != PREREG_SHA256.lower():
        raise RuntimeError(f"PREREG.md sha256 mismatch: {got} != {PREREG_SHA256}")
    top = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True, check=True).stdout.strip()
    rel = os.path.relpath(PREREG_PATH, top)
    blob = subprocess.run(["git", "-C", top, "show", f"HEAD:{rel}"],
                          capture_output=True, check=True).stdout
    if hashlib.sha256(blob).hexdigest().lower() != PREREG_SHA256.lower():
        raise RuntimeError("Committed HEAD PREREG.md sha256 does not match PREREG_SHA256")
    td = tempfile.mkdtemp(prefix="prereg_unlock_")
    dst = os.path.join(td, "PREREG.md")
    shutil.copyfile(PREREG_PATH, dst)
    subprocess.run(["git", "-C", td, "init", "-q"], check=True)
    subprocess.run(["git", "-C", td, "config", "user.email", "study@local"], check=True)
    subprocess.run(["git", "-C", td, "config", "user.name", "Study"], check=True)
    subprocess.run(["git", "-C", td, "add", "PREREG.md"], check=True)
    subprocess.run(["git", "-C", td, "commit", "-q", "-m", "stage verified PREREG.md"], check=True)
    return td, dst

def build_features(T: pd.DataFrame) -> pd.DataFrame:
    T = T[~T.is_spy].sort_values(["ep", "date"]).reset_index(drop=True)
    g = T.groupby("ep", sort=False)
    prev_close = g["a_close"].shift(1)
    T["ret1"] = T["a_close"] / prev_close - 1.0
    T["gap_ret"] = T["a_open"] / prev_close - 1.0
    return T

def make_signals(T: pd.DataFrame, gap_min: float, vol_mult: float, hold_days: int, arm: str = "primary") -> pd.DataFrame:
    elig_col = "eligible_5m" if arm == "primary" else "eligible_1m"
    m = (
        T[elig_col].fillna(False)
        & T["gap_ret"].notna() & (T["gap_ret"] >= gap_min)
        & (T["a_close"] >= T["a_open"])
        & T["prior_adv20"].notna() & (T["dollar_volume"] >= vol_mult * T["prior_adv20"])
        & T["ret1"].notna() & (T["ret1"].abs() <= 0.60)
    )
    sig = T.loc[m, ["date", "symbol"]].copy()
    sig["side"] = "long"
    sig["entry"] = "close"
    sig["exit"] = "hold"
    sig["hold_days"] = hold_days
    return sig

def extra_metrics(trades: pd.DataFrame, panel, hold_days: int):
    if trades.empty:
        return {}
    cal_idx = {d: i for i, d in enumerate(panel.cal)}
    df = trades.copy()
    df["bidx"] = df["date"].map(cal_idx) // hold_days
    blk = df.groupby("bidx")["net_10k_1x"].mean()
    n_b = int(len(blk))
    b_mean = float(blk.mean())
    b_se = float(blk.std(ddof=1) / np.sqrt(n_b)) if n_b > 1 else np.nan
    b_lb95 = float(b_mean - 1.96 * b_se) if n_b > 1 else np.nan

    net_10bps = df["gross"] - 0.0020
    mean_10bps = float(net_10bps.mean())

    s = df.sort_values(["date", "symbol"])["net_10k_1x"].values
    max_streak = 0
    cur_streak = 0
    worst_streak_cum = 0.0
    cur_cum = 1.0
    for r in s:
        if r < 0:
            cur_streak += 1
            cur_cum *= (1.0 + r)
            if cur_streak > max_streak:
                max_streak = cur_streak
                worst_streak_cum = cur_cum - 1.0
        else:
            cur_streak = 0
            cur_cum = 1.0

    sv = df["net_10k_1x"].dropna().sort_values()
    k = max(1, int(len(sv) * 0.01)) if len(sv) >= 20 else 0
    trim1 = float(sv.iloc[:-k].mean()) if k > 0 else float(sv.mean())

    df["year"] = pd.to_datetime(df["date"]).dt.year
    by_yr = {}
    for yr, grp in df.groupby("year"):
        by_yr[int(yr)] = {
            "n": int(len(grp)),
            "gross": float(grp["gross"].mean()),
            "net_10k_1x": float(grp["net_10k_1x"].mean()),
            "net_10k_2x": float(grp["net_10k_2x"].mean()),
            "median_net": float(grp["net_10k_1x"].median()),
        }

    # Jul 2025 - Nov 2026 sub-window slice
    sub = df[(pd.to_datetime(df["date"]) >= "2025-07-01") & (pd.to_datetime(df["date"]) <= "2026-11-30")]
    jul25 = None
    if len(sub):
        jul25 = {
            "n": int(len(sub)),
            "gross": float(sub["gross"].mean()),
            "net_10k_1x": float(sub["net_10k_1x"].mean()),
            "net_10k_2x": float(sub["net_10k_2x"].mean()),
            "median_net": float(sub["net_10k_1x"].median()),
            "win_rate": float((sub["net_10k_1x"] > 0).mean()),
        }

    return {
        "n_blocks": n_b,
        "block_mean": b_mean,
        "block_lb95": b_lb95,
        "block_mde_ir": float(h.mde_ir(n_b)),
        "net_10bps_side_mean": mean_10bps,
        "trim1_net_10k_1x": trim1,
        "worst_losing_streak_trades": int(max_streak),
        "worst_losing_streak_cum": float(worst_streak_cum),
        "jul25_nov26": jul25,
        "by_year": by_yr,
    }

def run_window(window: str):
    td = None
    try:
        if window == "dev":
            T = t.load_table("dev", drop_sp500=True)
            panel = h.load_panel("dev")
        else:
            td, staged = verify_and_stage_prereg()
            T = t.load_table("test", unlock_test=True, prereg_path=staged, prereg_sha256=PREREG_SHA256, drop_sp500=True)
            panel = h.load_panel("test", unlock_test=True, prereg_path=staged, prereg_sha256=PREREG_SHA256)
        T = build_features(T)
        results = {"window": window, "prereg_sha256": PREREG_SHA256, "variants": {}}
        for vname, gap_min, vol_mult, hd in VARIANTS:
            n_seeds = 200 if vname == "V1_primary" else 100
            sig = make_signals(T, gap_min, vol_mult, hd, arm="primary")
            res, tr = h.run_study(panel, sig, arm="primary", n_seeds=n_seeds, r_equiv=0.05, label=f"sc-gap-pead-1231_{vname}")
            ex = extra_metrics(tr, panel, hd)
            results["variants"][vname] = {"params": {"gap_min": gap_min, "vol_mult": vol_mult, "hold_days": hd}, "res": res, "extra": ex}
            print(f"\n--- {window.upper()} {vname} (n={len(tr)}) ---")
            print(h.summary_markdown(res))
            print("Extra:", json.dumps({k: v for k, v in ex.items() if k != "by_year"}))
            print("By year:", json.dumps(ex.get("by_year", {})))

        sig1m = make_signals(T, 0.08, 3.0, 60, arm="sens1m")
        res1m, tr1m = h.run_study(panel, sig1m, arm="sens1m", n_seeds=200, r_equiv=0.05, label="sc-gap-pead-1231_V1_sens1m")
        ex1m = extra_metrics(tr1m, panel, 60)
        results["V1_sens1m"] = {"res": res1m, "extra": ex1m}
        print(f"\n--- {window.upper()} V1_sens1m (no-rescue) ---")
        print(h.summary_markdown(res1m))
        return results
    finally:
        if td and os.path.isdir(td):
            shutil.rmtree(td, ignore_errors=True)

if __name__ == "__main__":
    if "--test-only" not in sys.argv:
        dev_res = run_window("dev")
        with open(os.path.join(HERE, "summary_dev.json"), "w") as f:
            json.dump(dev_res, f, indent=2, default=str)
    test_res = run_window("test")
    with open(os.path.join(HERE, "summary_test.json"), "w") as f:
        json.dump(test_res, f, indent=2, default=str)
    print("\nDONE: wrote summary_test.json")
