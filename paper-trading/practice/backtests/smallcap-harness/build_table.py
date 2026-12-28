#!/usr/bin/env python3
"""Build the shared small-cap daily table from the existing box data in /workspace/smallcap-universe/.

Output: /workspace/smallcap-universe/table/year=YYYY/part.parquet (box only, never committed).
Reads only existing files; downloads nothing. See TABLE.md in smallcap-harness/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smallcap_harness as h  # noqa: E402

DATA_DIR = h.DATA_DIR
TABLE_DIR = os.environ.get("SMALLCAP_TABLE_DIR", os.path.join(DATA_DIR, "table"))
SP500_INTERVALS = os.environ.get("SMALLCAP_SP500_INTERVALS", "/workspace/survfree-data/fja_intervals.csv")
HORIZONS = (1, 5, 10, 20, 40, 60)
FWD_COLS = [f"fwd_ret_{n}d" for n in HORIZONS]


def sha256(path):
    s = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            s.update(chunk)
    return s.hexdigest()


def sp500_flag(symbols, dates, path=SP500_INTERVALS):
    """Point-in-time S&P 500 membership: start_date <= date < end_date (end_date empty = still a member).
    Tickers in the interval file are the ticker as traded at the time, '.' written as '-'."""
    F = pd.read_csv(path)
    F["sym"] = F.ticker.astype(str).str.strip().str.replace(".", "-", regex=False)
    F["s"] = pd.to_datetime(F.start_date)
    F["e"] = pd.to_datetime(F.end_date).fillna(pd.Timestamp("2099-12-31"))
    sym = pd.Series(symbols).astype(str).str.replace(".", "-", regex=False).to_numpy()
    dts = pd.to_datetime(pd.Series(dates)).to_numpy()
    flag = np.zeros(len(sym), dtype=bool)
    order = pd.Series(np.arange(len(sym))).groupby(sym).indices
    for t, g in F.groupby("sym"):
        ix = order.get(t)
        if ix is None:
            continue
        d = dts[ix]
        m = np.zeros(len(ix), dtype=bool)
        for s, e in zip(g.s.to_numpy(), g.e.to_numpy()):
            m |= (d >= s) & (d < e)
        flag[ix] = m
    return flag


def forward_returns(B, last_cal_date, horizons=HORIZONS):
    """Close-to-close forward returns on split-adjusted closes, N bars ahead within the episode.

    Same convention as the harness close-entry hold of N sessions:
    - if the N-th later bar of the episode exists: a_close[t+N] / a_close[t] - 1
    - if the episode ends before that and its last bar is before the last calendar session
      (delisted / acquired / series ended): exit at the last available close (harness 'delisted_last_close')
    - if the episode is still alive at the end of the data (future unavailable): NaN
    B must be sorted by (ep, date). Numpy only, to keep memory low.
    """
    ep = B.ep.to_numpy()
    n_rows = len(B)
    change = np.r_[True, ep[1:] != ep[:-1]]
    starts = np.flatnonzero(change)
    ends = np.r_[starts[1:] - 1, n_rows - 1]
    ep_ix = np.cumsum(change) - 1
    end_row = ends[ep_ix]
    c = B.a_close.to_numpy(dtype=float)
    dates = B.date.to_numpy()
    ended = dates[end_row] < np.datetime64(pd.Timestamp(last_cal_date))
    last_close = c[end_row]
    idx = np.arange(n_rows)
    out, why = {}, {}
    for n in horizons:
        tgt = idx + n
        has = tgt <= end_row
        fut = c[np.minimum(tgt, n_rows - 1)]
        r = np.where(has, fut / c - 1, np.where(ended, last_close / c - 1, np.nan))
        out[n] = r
        why[n] = np.where(has, "planned", np.where(ended, "delisted_last_close", "unavailable"))
    return out, why


def prior_close_inputs(B):
    """Prior-bar inputs exactly as smallcap_harness.load_panel computes them (incl. >20-day stale gap)."""
    g = B.groupby("ep", sort=False)
    P = pd.DataFrame(index=B.index)
    for c in ("close", "adv20", "cs20", "sig20"):
        P["p_" + c] = g[c].shift(1)
    prev_date = g.date.shift(1)
    stale = (B.date - prev_date).dt.days > 20
    P.loc[stale, ["p_close", "p_adv20", "p_cs20", "p_sig20"]] = np.nan
    return P


def build(out_dir=TABLE_DIR):
    t0 = time.time()
    src = {f: os.path.join(DATA_DIR, f) for f in
           ("bars_episodes.parquet", "spread_panel.parquet", "episodes_classified.parquet", "corp_actions.json")}
    E = pd.read_parquet(src["episodes_classified.parquet"], columns=["ep", "label"])
    common = set(E.loc[E.label == "common", "ep"])
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    tb = pq.read_table(src["bars_episodes.parquet"],
                       columns=["symbol", "date", "ep", "open", "high", "low", "close", "volume"])
    keep = pc.is_in(tb["ep"], value_set=pa.array(sorted(common), type=tb["ep"].type))
    keep = pc.or_(keep, pc.equal(tb["symbol"], "SPY"))
    tb = tb.filter(keep)
    del keep
    B = tb.to_pandas()
    del tb
    B = B[(B.close > 0) & (B.open > 0) & (B.high > 0) & (B.low > 0)]
    B = B.sort_values(["ep", "date"]).reset_index(drop=True)
    S = pd.read_parquet(src["spread_panel.parquet"], columns=["ep", "date", "cs20", "adv20", "sig20"])
    B = B.merge(S, on=["ep", "date"], how="left")
    del S
    B["adjf"] = h._split_adjust(B)
    for c in ("open", "high", "low", "close"):
        B["a_" + c] = B[c] * B["adjf"]
    print(f"panel rows {len(B)} loaded {time.time()-t0:.1f}s", flush=True)

    cal = np.sort(B.loc[B.symbol == "SPY", "date"].unique())
    last_cal = pd.Timestamp(cal[-1])
    P = prior_close_inputs(B)
    T = pd.DataFrame({
        "symbol": B.symbol.astype(str),
        "date": B.date,
        "ep": B.ep.astype("int64"),
        "open": B.open, "high": B.high, "low": B.low, "close": B.close,
        "volume": B.volume.astype("int64"),
    })
    T["dollar_volume"] = B.close * B.volume
    T["adv20"] = B.adv20                      # 20d median dollar volume, same-day close
    T["cs20"] = B.cs20                        # 20d Corwin-Schultz spread (full), same-day close
    T["cs20_half"] = B.cs20 / 2               # h in the frozen cost formula
    T["sigma20"] = B.sig20
    T["adjf"] = B.adjf
    for c in ("a_open", "a_high", "a_low", "a_close"):
        T[c] = B[c]
    # prior-close inputs: what a trade decided on this date uses (eligibility and entry cost)
    T["prior_close"] = P.p_close
    T["prior_adv20"] = P.p_adv20
    T["prior_cs20_half"] = P.p_cs20 / 2
    T["prior_sigma20"] = P.p_sig20
    # entry-cost inputs with the harness fallback (prior -> same day -> conservative constants)
    A = type("A", (), {})()
    A.p_cs20 = P.p_cs20.to_numpy(); A.p_sig20 = P.p_sig20.to_numpy(); A.p_adv20 = P.p_adv20.to_numpy()
    A.cs20 = B.cs20.to_numpy(); A.sig20 = B.sig20.to_numpy(); A.adv20 = B.adv20.to_numpy()
    cs, sg, ad = h._cost_inputs(A, np.arange(len(B)))
    T["cost_side_10k"] = h.cost_side(cs, sg, 10000.0, ad)
    T["cost_side_10k_2x"] = 2.0 * T["cost_side_10k"]
    base = (P.p_close >= h.MIN_PRICE) & P.p_cs20.notna() & P.p_sig20.notna()
    T["eligible_5m"] = (base & (P.p_adv20 >= h.ARMS["primary"])).to_numpy()
    T["eligible_1m"] = (base & (P.p_adv20 >= h.ARMS["sens1m"])).to_numpy()
    spy = (B.symbol == "SPY").to_numpy()
    T.loc[spy, ["eligible_5m", "eligible_1m"]] = False
    T["sp500_member"] = sp500_flag(B.symbol, B.date)
    T.loc[spy, "sp500_member"] = False
    ep_last = B.groupby("ep", sort=False).date.transform("max")
    T["delisted"] = (ep_last < last_cal).to_numpy()
    T["episode_last_date"] = ep_last.to_numpy()
    T["is_spy"] = spy
    fr, why = forward_returns(B, last_cal)
    for n in HORIZONS:
        T[f"fwd_ret_{n}d"] = fr[n]
    T["fwd_exit_60d"] = why[60]
    T["year"] = B.date.dt.year.astype("int32")
    print(f"columns done {time.time()-t0:.1f}s", flush=True)

    tmp = out_dir.rstrip("/") + ".tmp-build"
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)
    T.to_parquet(tmp, partition_cols=["year"], index=False, compression="zstd")
    manifest = {
        "built_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        "rows": int(len(T)),
        "symbols": int(T.symbol.nunique()),
        "episodes": int(T.ep.nunique()),
        "date_min": str(T.date.min().date()),
        "date_max": str(T.date.max().date()),
        "last_calendar_session": str(last_cal.date()),
        "rows_by_year": {int(k): int(v) for k, v in T.year.value_counts().sort_index().items()},
        "sources": {f: {"sha256": sha256(p), "bytes": os.path.getsize(p)} for f, p in src.items()},
        "sp500_intervals": {"path": SP500_INTERVALS, "sha256": sha256(SP500_INTERVALS)},
        "costmodel_sha256": h.costmodel_sha256(),
        "columns": {c: str(t) for c, t in T.drop(columns="year").dtypes.items()},
    }
    with open(os.path.join(tmp, "_manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    if os.path.exists(out_dir):
        old = out_dir.rstrip("/") + ".old-build"
        if os.path.exists(old):
            shutil.rmtree(old)
        os.rename(out_dir, old)
        os.rename(tmp, out_dir)
        shutil.rmtree(old)
    else:
        os.rename(tmp, out_dir)
    print(json.dumps({k: manifest[k] for k in ("rows", "symbols", "episodes", "date_min", "date_max", "rows_by_year")}))
    print(f"done {time.time()-t0:.1f}s -> {out_dir}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=TABLE_DIR)
    a = ap.parse_args()
    build(a.out)
