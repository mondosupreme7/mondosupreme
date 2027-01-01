#!/usr/bin/env python3
"""Pre-registered study: Non-S&P 500 SEC FTD Spike Forced-Buy-In Drift (sc-ftd-squeeze-0101).
Simulated paper-trading research only.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.environ.get(
    "SMALLCAP_HARNESS_DIR",
    os.path.abspath(os.path.join(HERE, "..", "smallcap-harness")),
)
if not os.path.isdir(HARNESS):
    HARNESS = "/workspace/studies-2026-12-31/repo/paper-trading/practice/backtests/smallcap-harness"
sys.path.insert(0, HARNESS)

import smallcap_harness as h
import smallcap_table as t

FTD_DIR = os.environ.get("SMALLCAP_FTD_DIR", "/workspace/smallcap-universe/ftd")
PREREG_PATH = os.path.join(HERE, "PREREG.md")
PREREG_SHA256 = "82b9c901242c3222acb95a2076d9a5222d1f8f8cb521da4e8507a4bdc0f3e213"

# 6 pre-registered variants (1 primary + 5 symmetric +-1-step neighbours)
VARIANTS = [
    ("V1_primary",  0.50, 3, 40),
    ("V2_ratio35",  0.35, 3, 40),
    ("V3_ratio75",  0.75, 3, 40),
    ("V4_hold20",   0.50, 3, 20),
    ("V5_hold60",   0.50, 3, 60),
    ("V6_days2",    0.50, 2, 40),
]

MONTH_MAP = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}

def parse_ftd_filename(bn: str):
    m = re.search(r"cnsfails?(\d{4})(\d{2})([ab])\.txt$", bn, re.IGNORECASE)
    if m:
        return int(m.group(1)), int(m.group(2)), m.group(3).lower()
    m2 = re.search(
        r"SEC Failed To Deliver\s+([A-Za-z]+)\s+(\d{4})\s+(first|second)\s+half\.txt$",
        bn, re.IGNORECASE
    )
    if m2:
        mo = MONTH_MAP.get(m2.group(1).lower())
        if mo:
            return int(m2.group(2)), mo, ("a" if m2.group(3).lower() == "first" else "b")
    return None

def load_ftd_events(trading_dates, start_date: str, end_date: str) -> pd.DataFrame:
    """Parse SEC FTD half-month files whose conservative publication date falls in [start_date, end_date].
    Conservative publication date (zero lookahead):
      - half 'a' (1st-15th of YYYY-MM) -> first trading session >= YYYY-(MM+1)-01
      - half 'b' (16th-end of YYYY-MM) -> first trading session >= YYYY-(MM+1)-16
    """
    td = np.sort(pd.to_datetime(trading_dates).unique())
    t0 = pd.Timestamp(start_date)
    t1 = pd.Timestamp(end_date)
    rows = []
    used = 0
    for fp in sorted(glob.glob(os.path.join(FTD_DIR, "*"))):
        parsed = parse_ftd_filename(os.path.basename(fp))
        if not parsed:
            continue
        yr, mo, half = parsed
        next_yr, next_mo = (yr + 1, 1) if mo == 12 else (yr, mo + 1)
        pub_min = pd.Timestamp(year=next_yr, month=next_mo, day=1 if half == "a" else 16)
        if pub_min < t0 - pd.Timedelta(days=10) or pub_min > t1:
            continue
        idx = np.searchsorted(td, pub_min)
        if idx >= len(td):
            continue
        pub_date = pd.Timestamp(td[idx])
        if pub_date < t0 or pub_date > t1:
            continue
        used += 1
        try:
            df = pd.read_csv(fp, sep="|", dtype=str, on_bad_lines="skip", encoding="latin-1")
        except Exception:
            continue
        cols = {c.strip().upper(): c for c in df.columns}
        c_sym = cols.get("SYMBOL")
        c_qty = cols.get("QUANTITY (FAILS)")
        c_prc = cols.get("PRICE")
        c_dt  = cols.get("SETTLEMENT DATE")
        if not (c_sym and c_qty and c_prc and c_dt):
            continue
        sub = df[[c_dt, c_sym, c_qty, c_prc]].copy()
        sub.columns = ["sdate", "symbol", "qty", "price"]
        sub["symbol"] = sub["symbol"].astype(str).str.strip().str.replace(".", "-", regex=False)
        sub["qty"] = pd.to_numeric(sub["qty"], errors="coerce")
        sub["price"] = pd.to_numeric(sub["price"], errors="coerce")
        sub = sub.dropna(subset=["qty", "price"])
        sub = sub[(sub["qty"] > 0) & (sub["price"] > 0)]
        sub["ftd_dv"] = sub["qty"] * sub["price"]
        agg = sub.groupby("symbol", as_index=False).agg(
            ftd_days=("sdate", "nunique"),
            max_ftd_dv=("ftd_dv", "max"),
        )
        agg["date"] = pub_date
        rows.append(agg)
    print(f"FTD files parsed for {start_date}..{end_date}: {used}")
    return pd.concat(rows, ignore_index=True)

def make_signals(T: pd.DataFrame, ftd_agg: pd.DataFrame, adv_ratio: float,
                 min_days: int, hold_days: int, min_ftd_dv: float = 2_500_000.0,
                 arm: str = "primary") -> pd.DataFrame:
    elig = "eligible_5m" if arm == "primary" else "eligible_1m"
    sub = T.loc[T[elig].fillna(False), ["date", "symbol", "prior_adv20"]].copy()
    sub["date"] = pd.to_datetime(sub["date"])
    m = sub.merge(ftd_agg, on=["date", "symbol"], how="inner")
    m = m[
        (m["ftd_days"] >= min_days)
        & (m["max_ftd_dv"] >= min_ftd_dv)
        & (m["max_ftd_dv"] >= adv_ratio * m["prior_adv20"])
    ]
    sig = m[["date", "symbol"]].drop_duplicates().copy()
    sig["side"] = "long"
    sig["entry"] = "close"
    sig["exit"] = "hold"
    sig["hold_days"] = hold_days
    return sig

def verify_and_stage_prereg():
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
    max_streak = cur_streak = 0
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
            s_dt, e_dt = "2016-01-01", "2020-12-31"
        else:
            td, staged = verify_and_stage_prereg()
            T = t.load_table("test", unlock_test=True, prereg_path=staged, prereg_sha256=PREREG_SHA256, drop_sp500=True)
            panel = h.load_panel("test", unlock_test=True, prereg_path=staged, prereg_sha256=PREREG_SHA256)
            s_dt, e_dt = "2021-01-01", "2026-11-30"
        T = T[~T["is_spy"]].reset_index(drop=True)
        ftd_agg = load_ftd_events(T["date"].unique(), s_dt, e_dt)
        results = {"window": window, "prereg_sha256": PREREG_SHA256, "variants": {}}
        for vname, ratio, mdays, hd in VARIANTS:
            n_seeds = 200 if vname == "V1_primary" else 100
            sig = make_signals(T, ftd_agg, ratio, mdays, hd, arm="primary")
            res, tr = h.run_study(panel, sig, arm="primary", n_seeds=n_seeds, r_equiv=0.05, label=f"sc-ftd-squeeze-0101_{vname}")
            ex = extra_metrics(tr, panel, hd)
            results["variants"][vname] = {"params": {"adv_ratio": ratio, "min_days": mdays, "hold_days": hd}, "res": res, "extra": ex}
            print(f"\n--- {window.upper()} {vname} (n={len(tr)}) ---")
            print(h.summary_markdown(res))
            print("Extra:", json.dumps({k: v for k, v in ex.items() if k != "by_year"}))
            print("By year:", json.dumps(ex.get("by_year", {})))

        sig1m = make_signals(T, ftd_agg, 0.50, 3, 40, arm="sens1m")
        res1m, tr1m = h.run_study(panel, sig1m, arm="sens1m", n_seeds=200, r_equiv=0.05, label="sc-ftd-squeeze-0101_V1_sens1m")
        ex1m = extra_metrics(tr1m, panel, 40)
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
    print("\nDONE: wrote summary_dev.json and summary_test.json")
