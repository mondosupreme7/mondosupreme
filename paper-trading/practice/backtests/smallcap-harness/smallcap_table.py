#!/usr/bin/env python3
"""Loader for the shared small-cap daily table (simulated paper-trading research only).

Table: /workspace/smallcap-universe/table/year=YYYY/part.parquet (box only, never committed).
Built by build_table.py from the existing /workspace/smallcap-universe/ files.

Test-window lock: rows dated 2021-01-01 or later are returned only for window="test" with
unlock_test=True and the path and sha256 of a committed, unmodified PREREG.md, exactly as
smallcap_harness.load_panel requires. The lock covers the fwd_ outcome columns too.

fwd_ret_*d columns are OUTCOME LABELS (future returns). Never use them as features or to pick
signals. load_table() leaves them out unless include_labels=True; load_labels() returns only keys
and labels.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

import smallcap_harness as h

TABLE_DIR = os.environ.get("SMALLCAP_TABLE_DIR", os.path.join(h.DATA_DIR, "table"))
HORIZONS = (1, 5, 10, 20, 40, 60)
FWD_COLS = [f"fwd_ret_{n}d" for n in HORIZONS]
LABEL_COLS = FWD_COLS + ["fwd_exit_60d"]
KEY_COLS = ["symbol", "date", "ep"]
# Columns the harness panel is built from, in the harness cache's column order.
PANEL_COLS = ["symbol", "date", "ep", "open", "high", "low", "close", "volume",
              "cs20", "adv20", "sig20", "adjf", "a_open", "a_high", "a_low", "a_close"]


def manifest(table_dir=None):
    with open(os.path.join(table_dir or TABLE_DIR, "_manifest.json")) as f:
        return json.load(f)


def _read(window, columns, table_dir=None):
    table_dir = table_dir or TABLE_DIR
    if not os.path.isdir(table_dir):
        raise FileNotFoundError(f"small-cap table not found at {table_dir}; build it with build_table.py")
    start, end = h.WINDOWS[window]
    years = range(start.year, end.year + 1)
    files = [os.path.join(table_dir, f"year={y}") for y in years]
    files = [f for f in files if os.path.isdir(f)]
    cols = list(dict.fromkeys(list(columns) + ["date"]))
    # the table names the harness sig20 column sigma20
    read_cols = ["sigma20" if c == "sig20" else c for c in cols]
    parts = [pd.read_parquet(f, columns=read_cols) for f in files]
    T = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=read_cols)
    if "sigma20" in T.columns and "sig20" in cols:
        T = T.rename(columns={"sigma20": "sig20"})
    T = T[(T.date >= start) & (T.date <= end)]
    # hard guard: a dev read never returns a row dated 2021-01-01 or later
    if window == "dev" and len(T) and T.date.max() >= h.WINDOWS["test"][0]:
        raise RuntimeError("dev read returned test-window rows")
    return T


def load_table(window="dev", unlock_test=False, prereg_path=None, prereg_sha256=None,
               columns=None, include_labels=False, drop_sp500=False, eligible=None,
               table_dir=None) -> pd.DataFrame:
    """Rows of the shared table for a window.

    window: "dev" (2016-01-01..2020-12-31) or "test" (2021-01-01..2026-11-30, locked).
    columns: subset to read (default: all feature columns, plus labels if include_labels).
    include_labels: also return fwd_ outcome columns (labels, never features).
    drop_sp500: drop rows flagged as point-in-time S&P 500 members (small-cap default since Dec 27).
    eligible: None, "primary" (>= $5 and prior ADV20 >= $5M) or "sens1m" (>= $1M).
    """
    h.check_window(window, unlock_test, prereg_path, prereg_sha256)
    all_cols = list(manifest(table_dir)["columns"])
    feature_cols = [c for c in all_cols if c not in LABEL_COLS]
    if columns is None:
        cols = feature_cols + (LABEL_COLS if include_labels else [])
    else:
        cols = list(columns)
        bad = [c for c in cols if c in LABEL_COLS]
        if bad and not include_labels:
            raise ValueError(f"{bad} are outcome labels; pass include_labels=True to read them")
        unknown = [c for c in cols if c not in all_cols]
        if unknown:
            raise ValueError(f"unknown columns {unknown}")
    T = _read(window, cols + ["sp500_member", "eligible_5m", "eligible_1m"], table_dir)
    if drop_sp500:
        T = T[~T.sp500_member]
    if eligible is not None:
        if eligible not in h.ARMS:
            raise ValueError(f"unknown arm {eligible!r}")
        T = T[T["eligible_5m" if eligible == "primary" else "eligible_1m"]]
    T = T[cols].sort_values([c for c in ("ep", "symbol", "date") if c in cols]).reset_index(drop=True)
    if include_labels or any(c in LABEL_COLS for c in cols):
        T = _window_labels(T, window, unlock_test, prereg_path, prereg_sha256, table_dir)
    return T


def load_labels(window="dev", unlock_test=False, prereg_path=None, prereg_sha256=None,
                table_dir=None) -> pd.DataFrame:
    """Keys (symbol, date, ep) plus fwd_ outcome labels only. Labels, never features."""
    T = load_table(window, unlock_test, prereg_path, prereg_sha256,
                   columns=KEY_COLS + LABEL_COLS, include_labels=True, table_dir=table_dir)
    return T


def _window_labels(T, window, unlock_test, prereg_path, prereg_sha256, table_dir):
    """Make stored full-history labels consistent with the harness window.

    Stored fwd_ values use every bar through the last session in the data. Inside a window the
    harness treats a planned exit after the window end, while the series is still alive, as
    incomplete (dropped), so dev never reads 2021 bars. Recompute labels on the window's own rows
    with build_table.forward_returns, using the window's last calendar session.
    """
    import build_table as bt
    base = _read(window, ["symbol", "date", "ep", "a_close"], table_dir)
    base = base.sort_values(["ep", "date"]).reset_index(drop=True)
    last_cal = base.loc[base.symbol == "SPY", "date"].max()
    fr, why = bt.forward_returns(base, last_cal)
    lab = base[KEY_COLS].copy()
    for n in HORIZONS:
        lab[f"fwd_ret_{n}d"] = fr[n]
    lab["fwd_exit_60d"] = why[60]
    keep = [c for c in T.columns if c not in LABEL_COLS]
    return T[keep].merge(lab, on=KEY_COLS, how="left")[[c for c in T.columns]]


def load_panel_frame(window="dev", unlock_test=False, prereg_path=None, prereg_sha256=None,
                     table_dir=None) -> pd.DataFrame:
    """The harness panel frame (same columns, dtypes and row order as the old build_panel)."""
    h.check_window(window, unlock_test, prereg_path, prereg_sha256)
    T = _read(window, PANEL_COLS, table_dir)
    B = T[PANEL_COLS].sort_values(["ep", "date"]).reset_index(drop=True)
    return B
