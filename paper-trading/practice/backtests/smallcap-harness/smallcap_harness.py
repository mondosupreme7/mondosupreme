#!/usr/bin/env python3
"""Reusable small-cap / fast-signal study harness (simulated paper-trading research only).

See README.md. Data stays on the box under /workspace/smallcap-universe/ and is never committed.
The cost model is the frozen spec in ../smallcap-costmodel-1226/PREREG.md; its function is imported
from ../smallcap-costmodel-1226/study.py and is never recalibrated here.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import subprocess
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
def _find_costmodel_dir():
    if os.environ.get("SMALLCAP_COSTMODEL_DIR"):
        return os.environ["SMALLCAP_COSTMODEL_DIR"]
    for c in (os.path.join(HERE, "..", "smallcap-costmodel-1226"),
              "/workspace/smallcap-readiness/repo/paper-trading/practice/backtests/smallcap-costmodel-1226",
              "/workspace/smallcap-universe/record"):
        if os.path.exists(os.path.join(c, "study.py")):
            return os.path.normpath(c)
    return os.path.normpath(os.path.join(HERE, "..", "smallcap-costmodel-1226"))


COSTMODEL_DIR = _find_costmodel_dir()
DATA_DIR = os.environ.get("SMALLCAP_DATA_DIR", "/workspace/smallcap-universe/")
CACHE_DIR = os.environ.get("SMALLCAP_CACHE_DIR", "/workspace/smallcap-harness/cache/")

WINDOWS = {
    "dev": (pd.Timestamp("2016-01-01"), pd.Timestamp("2020-12-31")),
    "test": (pd.Timestamp("2021-01-01"), pd.Timestamp("2026-11-30")),
}
RECENT_SLICE = (pd.Timestamp("2025-07-01"), pd.Timestamp("2026-11-30"))

# Eligibility arms (ADDENDUM-coverage.md section 1).
ARMS = {"primary": 5e6, "sens1m": 1e6}
ARM_LABEL = {"primary": "primary: price >= $5 and 20d median dollar volume >= $5M",
             "sens1m": "sensitivity, no-rescue: price >= $5 and 20d median dollar volume >= $1M"}
MIN_PRICE = 5.0

# Order sizes and stress lines (frozen cost spec sections 3-4).
ORDER_SIZES = {"200": 200.0, "10k": 10000.0, "100k": 100000.0}
PRIMARY_SIZE = "10k"
STRESS = {"1x": 1.0, "1.5x": 1.5, "2x": 2.0}

# Delisted coverage, conservative primary $5M lower bound (ADDENDUM-coverage.md section 3).
COVERAGE = {
    2016: 0.841, 2017: 0.711, 2018: 0.847, 2019: 0.832, 2020: 0.918,
    2021: 0.918, 2022: 0.764, 2023: 0.948, 2024: 0.947, 2025: 0.992, 2026: 0.912,
}
FLAGGED_DEV_YEARS = (2016, 2017, 2018, 2019)

ENTRY_RULES = ("close", "next_open", "open")
EXIT_RULES = ("hold", "overnight", "intraday")


class TestWindowLocked(RuntimeError):
    pass


# ----------------------------------------------------------------------------- frozen cost model
def _load_costmodel():
    path = os.path.join(COSTMODEL_DIR, "study.py")
    spec = importlib.util.spec_from_file_location("smallcap_costmodel_study", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_CM = None


def cost_side(cs20, sigma20, order_usd, adv_usd):
    """Frozen per-side cost. Delegates to the committed cost-model code (PR #462)."""
    global _CM
    if _CM is None:
        _CM = _load_costmodel()
    return _CM.cost_side(cs20, sigma20, order_usd, adv_usd)


def costmodel_sha256():
    out = {}
    for f in ("study.py", "PREREG.md", "ADDENDUM-coverage.md"):
        p = os.path.join(COSTMODEL_DIR, f)
        if os.path.exists(p):
            out[f] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


# ----------------------------------------------------------------------------- window lock
def check_window(window, unlock_test=False, prereg_path=None, prereg_sha256=None):
    """Dev is always allowed. Test needs unlock_test=True and the sha256 of a committed PREREG.md."""
    if window == "dev":
        return
    if window != "test":
        raise ValueError(f"unknown window {window!r}")
    if not unlock_test:
        raise TestWindowLocked("test window 2021-01-01..2026-11-30 is locked: pass unlock_test=True "
                               "with prereg_path and prereg_sha256 of a committed PREREG.md")
    if not prereg_path or not prereg_sha256:
        raise TestWindowLocked("test unlock needs prereg_path and prereg_sha256")
    if not os.path.exists(prereg_path):
        raise TestWindowLocked(f"PREREG file not found: {prereg_path}")
    got = hashlib.sha256(open(prereg_path, "rb").read()).hexdigest()
    if got.lower() != str(prereg_sha256).lower():
        raise TestWindowLocked("PREREG sha256 mismatch: file differs from the committed pre-registration")
    d = os.path.dirname(os.path.abspath(prereg_path))
    try:
        rel = subprocess.run(["git", "-C", d, "ls-files", "--error-unmatch", os.path.basename(prereg_path)],
                             capture_output=True, text=True, check=True).stdout.strip()
        blob = subprocess.run(["git", "-C", d, "show", f"HEAD:{rel}"], capture_output=True, check=True).stdout
        dirty = subprocess.run(["git", "-C", d, "status", "--porcelain", "--", rel],
                               capture_output=True, text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        raise TestWindowLocked("PREREG.md is not committed in git") from e
    if hashlib.sha256(blob).hexdigest() != got or dirty:
        raise TestWindowLocked("PREREG.md differs from its committed version")


# ----------------------------------------------------------------------------- panel
def _split_adjust(B):
    """Same back-adjustment as the cost-model build (estimators.split_adjust)."""
    ca = json.load(open(os.path.join(DATA_DIR, "corp_actions.json")))
    ev = []
    for k in ("forward_splits", "reverse_splits"):
        for x in ca.get(k, []):
            if x.get("symbol") and x.get("new_rate") and x.get("old_rate"):
                ev.append((x["symbol"].replace(".", "-"), pd.Timestamp(x["ex_date"]), x["old_rate"] / x["new_rate"]))
    for x in ca.get("stock_dividends", []):
        if x.get("symbol") and x.get("rate"):
            ev.append((x["symbol"].replace(".", "-"), pd.Timestamp(x["ex_date"]), 1.0 / x["rate"]))
    E = pd.DataFrame(ev, columns=["sym", "ex", "ratio"])
    E = E[(E.ratio > 0) & np.isfinite(E.ratio)]
    Eg = {s: g for s, g in E.groupby("sym")}
    fac = np.ones(len(B))
    dates = B.date.to_numpy()
    syms = B.symbol.str.replace(".", "-", regex=False)
    for s, ix in syms.groupby(syms).indices.items():
        g = Eg.get(s)
        if g is None:
            continue
        f = np.ones(len(ix))
        for ex, ratio in zip(g.ex.to_numpy(), g.ratio.to_numpy()):
            f = np.where(dates[ix] < ex, f * ratio, f)
        fac[ix] = f
    return fac


def build_panel(window="dev", unlock_test=False, prereg_path=None, prereg_sha256=None, rebuild=False):
    """Build (or load) the harness panel for a window, read from the shared small-cap table.

    Source: /workspace/smallcap-universe/table/ (see TABLE.md), built by build_table.py from the same
    bars_episodes / spread_panel / episodes_classified files and the same filters and split adjustment
    as the original build below, so the frame is identical. Dev reads only year partitions up to 2020;
    test rows (2021-01-01 onward) need the unlock. The original raw build is kept as
    build_panel_from_raw() for checking the table. `rebuild` is accepted for API compatibility and
    has no effect when reading the table.
    """
    check_window(window, unlock_test, prereg_path, prereg_sha256)
    import smallcap_table
    return smallcap_table.load_panel_frame(window, unlock_test, prereg_path, prereg_sha256)


def build_panel_from_raw(window="dev", unlock_test=False, prereg_path=None, prereg_sha256=None, rebuild=False):
    """Original build from the raw universe files (pre-table behaviour), cached in CACHE_DIR."""
    check_window(window, unlock_test, prereg_path, prereg_sha256)
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache = os.path.join(CACHE_DIR, f"panel_{window}.parquet")
    if os.path.exists(cache) and not rebuild:
        return pd.read_parquet(cache)
    end = WINDOWS["dev"][1] if window == "dev" else WINDOWS["test"][1]
    flt = [("date", "<=", end)]
    E = pd.read_parquet(os.path.join(DATA_DIR, "episodes_classified.parquet"), columns=["ep", "label"])
    common = set(E.loc[E.label == "common", "ep"])
    B = pd.read_parquet(os.path.join(DATA_DIR, "bars_episodes.parquet"), filters=flt,
                        columns=["symbol", "date", "ep", "open", "high", "low", "close", "volume"])
    B = B[B.ep.isin(common) | (B.symbol == "SPY")]
    B = B[(B.close > 0) & (B.open > 0) & (B.high > 0) & (B.low > 0)]
    B = B.sort_values(["ep", "date"]).reset_index(drop=True)
    S = pd.read_parquet(os.path.join(DATA_DIR, "spread_panel.parquet"), filters=flt,
                        columns=["ep", "date", "cs20", "adv20", "sig20"])
    B = B.merge(S, on=["ep", "date"], how="left")
    B["adjf"] = _split_adjust(B)
    for c in ("open", "high", "low", "close"):
        B["a_" + c] = B[c] * B["adjf"]
    B.to_parquet(cache)
    return B


@dataclass
class Panel:
    window: str
    df: pd.DataFrame
    cal: np.ndarray                 # trading calendar (datetime64)
    starts: np.ndarray              # first row of each episode in df
    ends: np.ndarray                # last row (inclusive) of each episode
    ep_of_row: np.ndarray
    key_index: pd.Series = field(repr=False, default=None)   # (symbol, date) -> row
    spy_rows: np.ndarray = None

    def rows_for(self, symbols, dates):
        idx = pd.MultiIndex.from_arrays([pd.Index(symbols).astype(str), pd.to_datetime(dates)])
        return self.key_index.reindex(idx).to_numpy()


def load_panel(window="dev", unlock_test=False, prereg_path=None, prereg_sha256=None, rebuild=False) -> Panel:
    check_window(window, unlock_test, prereg_path, prereg_sha256)
    B = build_panel(window, unlock_test, prereg_path, prereg_sha256, rebuild)
    B = B.sort_values(["ep", "date"]).reset_index(drop=True)
    ep = B.ep.to_numpy()
    change = np.r_[True, ep[1:] != ep[:-1]]
    starts_rows = np.flatnonzero(change)
    ends_rows = np.r_[starts_rows[1:] - 1, len(B) - 1]
    ep_ix = np.cumsum(change) - 1
    # position within episode and episode bounds per row
    B["pos"] = np.arange(len(B)) - starts_rows[ep_ix]
    B["ep_start"] = starts_rows[ep_ix]
    B["ep_end"] = ends_rows[ep_ix]
    # prior-close (previous bar of the same episode) values: eligibility and cost inputs
    g = B.groupby("ep", sort=False)
    B["p_close"] = g.close.shift(1)
    B["p_adv20"] = g.adv20.shift(1)
    B["p_cs20"] = g.cs20.shift(1)
    B["p_sig20"] = g.sig20.shift(1)
    B["prev_date"] = g.date.shift(1)
    # a gap > 20 calendar days starts a new listing episode in practice; prior bar across such a gap is stale
    stale = (B.date - B.prev_date).dt.days > 20
    B.loc[stale, ["p_close", "p_adv20", "p_cs20", "p_sig20"]] = np.nan
    cal = np.sort(B.loc[B.symbol == "SPY", "date"].unique())
    B["cal_ix"] = np.searchsorted(cal, B.date.to_numpy())
    spy = B.symbol.to_numpy() == "SPY"
    nonspy = B[~spy]
    key = pd.Series(nonspy.index.to_numpy(), index=pd.MultiIndex.from_arrays([nonspy.symbol.astype(str), nonspy.date]))
    key = key[~key.index.duplicated()]
    return Panel(window, B, cal, starts_rows, ends_rows, ep_ix, key, np.flatnonzero(spy))


def eligibility_mask(df, arm="primary"):
    """Eligible if prior close >= $5, prior 20d median dollar volume >= arm floor, and cost inputs exist."""
    floor = ARMS[arm]
    return ((df.p_close >= MIN_PRICE) & (df.p_adv20 >= floor) & df.p_cs20.notna() & df.p_sig20.notna()).to_numpy()


def eligible_universe(panel: Panel, arm="primary", start=None, end=None):
    df = panel.df
    m = eligibility_mask(df, arm) & (df.symbol.to_numpy() != "SPY")
    if start is not None:
        m &= df.date.to_numpy() >= np.datetime64(pd.Timestamp(start))
    if end is not None:
        m &= df.date.to_numpy() <= np.datetime64(pd.Timestamp(end))
    return np.flatnonzero(m)


# ----------------------------------------------------------------------------- trade simulation
def normalize_candidates(c):
    c = c.copy()
    c["date"] = pd.to_datetime(c["date"])
    c["symbol"] = c["symbol"].astype(str)
    if "side" not in c:
        c["side"] = "long"
    c["side"] = c["side"].astype(str).str.lower().replace({"1": "long", "-1": "short", "buy": "long", "sell": "short"})
    if "entry" not in c:
        c["entry"] = "close"
    if "exit" not in c:
        c["exit"] = "hold"
    if "hold_days" not in c:
        c["hold_days"] = 1
    if "stop_pct" not in c:
        c["stop_pct"] = np.nan
    c["entry"] = c["entry"].astype(str).str.lower()
    c["exit"] = c["exit"].astype(str).str.lower()
    bad_e = ~c.entry.isin(ENTRY_RULES)
    bad_x = ~c.exit.isin(EXIT_RULES)
    if bad_e.any() or bad_x.any():
        raise ValueError(f"unknown entry/exit rules: {sorted(set(c.entry[bad_e]) | set(c.exit[bad_x]))}")
    if ((c.exit == "overnight") & (c.entry != "close")).any():
        raise ValueError("overnight exit requires entry='close'")
    if ((c.exit == "intraday") & (c.entry == "close")).any():
        raise ValueError("intraday exit requires entry='open' or 'next_open'")
    c["hold_days"] = c.hold_days.fillna(1).astype(int)
    if (c.hold_days < 1).any():
        raise ValueError("hold_days must be >= 1")
    c.loc[c.exit == "intraday", "hold_days"] = 1
    c.loc[c.exit == "overnight", "hold_days"] = 1
    if not c.side.isin(["long", "short"]).all():
        raise ValueError("side must be long or short")
    return c.reset_index(drop=True)


class _Arrays:
    def __init__(self, panel):
        df = panel.df
        self.o = df.a_open.to_numpy(); self.h = df.a_high.to_numpy()
        self.l = df.a_low.to_numpy(); self.c = df.a_close.to_numpy()
        self.cal = df.cal_ix.to_numpy()
        self.ep_end = df.ep_end.to_numpy()
        self.date = df.date.to_numpy()
        # cost inputs at the prior close of each row's day
        self.p_cs20 = df.p_cs20.to_numpy(); self.p_sig20 = df.p_sig20.to_numpy(); self.p_adv20 = df.p_adv20.to_numpy()
        # fallback: same-day values (used only if prior-close inputs are missing, e.g. first bar)
        self.cs20 = df.cs20.to_numpy(); self.sig20 = df.sig20.to_numpy(); self.adv20 = df.adv20.to_numpy()


def _cost_inputs(A, rows):
    cs = A.p_cs20[rows]; sg = A.p_sig20[rows]; ad = A.p_adv20[rows]
    m = ~(np.isfinite(cs) & np.isfinite(sg) & np.isfinite(ad) & (ad > 0))
    if m.any():
        cs = np.where(m, A.cs20[rows], cs); sg = np.where(m, A.sig20[rows], sg); ad = np.where(m, A.adv20[rows], ad)
    m = ~(np.isfinite(cs) & np.isfinite(sg) & np.isfinite(ad) & (ad > 0))
    # still missing: conservative fallbacks (median-like small-cap values)
    cs = np.where(m, 0.02, cs); sg = np.where(m, 0.05, sg); ad = np.where(m, 5e6, ad)
    return cs, sg, ad


def simulate(panel: Panel, cand: pd.DataFrame, rows: np.ndarray):
    """Simulate trades for candidate rows located at panel rows `rows` (signal-date rows).

    Returns a DataFrame with entry/exit rows, prices, gross return, hold length, exit reason and cost inputs.
    Trades whose planned exit lies beyond the window end (series still alive) are marked incomplete.
    """
    A = _Arrays(panel)
    n = len(cand)
    entry_rule = cand.entry.to_numpy(); exit_rule = cand.exit.to_numpy()
    hold = cand.hold_days.to_numpy(); stop = cand.stop_pct.to_numpy(dtype=float)
    side = np.where(cand.side.to_numpy() == "short", -1.0, 1.0)
    rows = rows.astype(float)
    ok = np.isfinite(rows)
    r = np.where(ok, rows, 0).astype(int)
    ep_end = A.ep_end[r]
    last_cal = len(panel.cal) - 1

    e_row = np.where(entry_rule == "next_open", r + 1, r)
    entry_ok = ok & (e_row <= ep_end)
    e_row_c = np.minimum(e_row, ep_end)
    entry_at_open = entry_rule != "close"
    entry_px = np.where(entry_at_open, A.o[e_row_c], A.c[e_row_c])

    # planned exit
    x_row = np.where(exit_rule == "overnight", e_row + 1,
                     np.where(exit_rule == "intraday", e_row, np.where(entry_rule == "close", e_row + hold, e_row + hold - 1)))
    exit_at_open = exit_rule == "overnight"
    beyond = x_row > ep_end
    # series ended before planned exit -> delisted/ended: exit at last available close
    ended_series = beyond & (A.cal[ep_end] < last_cal)
    incomplete = beyond & ~ended_series
    x_eff = np.where(beyond, ep_end, x_row)
    exit_open_eff = exit_at_open & ~beyond
    # planned exit row exists but is a later calendar day than planned (halt): next available close is used
    exit_px = np.where(exit_open_eff, A.o[x_eff], A.c[x_eff])
    reason = np.where(ended_series, "delisted_last_close", "planned")

    # zero-length guard: exit must not precede entry
    valid = entry_ok & ~incomplete & (x_eff >= e_row_c) & (entry_px > 0)

    # stops
    stop_hit = np.zeros(n, dtype=bool)
    has_stop = np.isfinite(stop) & (stop > 0)
    if has_stop.any():
        stop_px = np.where(side > 0, entry_px * (1 - stop), entry_px * (1 + stop))
        first = np.where(entry_at_open, e_row_c, e_row_c + 1)
        last = np.where(exit_open_eff, x_eff, x_eff)  # exit-at-open day: only its open is checked
        maxk = int(max(1, (last - first).max() + 1)) if n else 1
        done = np.zeros(n, dtype=bool)
        s_row = np.full(n, -1); s_px = np.full(n, np.nan)
        active = valid & has_stop
        for k in range(maxk):
            j = first + k
            inrange = active & ~done & (j <= last) & (j <= ep_end)
            if not inrange.any():
                if k > maxk:
                    break
                continue
            jj = np.minimum(j, ep_end)
            op = A.o[jj]
            gap = inrange & np.where(side > 0, op <= stop_px, op >= stop_px)
            only_open = exit_open_eff & (j == x_eff)
            touch = inrange & ~gap & ~only_open & np.where(side > 0, A.l[jj] <= stop_px, A.h[jj] >= stop_px)
            hit = gap | touch
            if hit.any():
                s_row[hit] = jj[hit]
                s_px[hit] = np.where(gap[hit], op[hit], stop_px[hit])
                done |= hit
        stop_hit = done
        x_eff = np.where(stop_hit, s_row, x_eff)
        exit_px = np.where(stop_hit, s_px, exit_px)
        reason = np.where(stop_hit, "stop", reason)

    gross = side * (exit_px / entry_px - 1)
    out = pd.DataFrame({
        "date": cand.date.to_numpy(), "symbol": cand.symbol.to_numpy(), "side": cand.side.to_numpy(),
        "entry": entry_rule, "exit": exit_rule, "hold_days": hold, "stop_pct": stop,
        "sig_row": r, "entry_row": e_row_c, "exit_row": x_eff,
        "entry_px": entry_px, "exit_px": exit_px, "gross": gross, "exit_reason": reason,
        "valid": valid, "incomplete": incomplete & entry_ok,
    })
    out["entry_date"] = A.date[e_row_c]
    out["exit_date"] = A.date[x_eff]
    out["sessions"] = np.maximum(1, A.cal[x_eff] - A.cal[e_row_c] + np.where(entry_at_open & ~(exit_open_eff & ~stop_hit), 1, 0))
    for tag, rr in (("in", e_row_c), ("out", x_eff)):
        cs, sg, ad = _cost_inputs(A, rr)
        out[f"cs20_{tag}"] = cs; out[f"sig20_{tag}"] = sg; out[f"adv20_{tag}"] = ad
    for sz, usd in ORDER_SIZES.items():
        cin = cost_side(out.cs20_in.to_numpy(), out.sig20_in.to_numpy(), usd, out.adv20_in.to_numpy())
        cout = cost_side(out.cs20_out.to_numpy(), out.sig20_out.to_numpy(), usd, out.adv20_out.to_numpy())
        out[f"cost_{sz}"] = cin + cout
    # R: stop distance where a stop exists
    out["R"] = np.where(has_stop, stop, np.nan)
    return out


def spy_returns(panel: Panel, trades: pd.DataFrame):
    """SPY return over each trade's own entry/exit timing (same entry rule, same exit timing)."""
    A = _Arrays(panel)
    spy = panel.spy_rows
    spy_by_cal = pd.Series(spy, index=A.cal[spy])
    e_cal = A.cal[trades.entry_row.to_numpy()]
    x_cal = A.cal[trades.exit_row.to_numpy()]
    er = spy_by_cal.reindex(e_cal).to_numpy(dtype=float)
    xr = spy_by_cal.reindex(x_cal).to_numpy(dtype=float)
    entry_open = trades.entry.to_numpy() != "close"
    exit_open = (trades.exit.to_numpy() == "overnight") & (trades.exit_reason.to_numpy() == "planned")
    ep = np.where(entry_open, A.o[np.nan_to_num(er).astype(int)], A.c[np.nan_to_num(er).astype(int)])
    xp = np.where(exit_open, A.o[np.nan_to_num(xr).astype(int)], A.c[np.nan_to_num(xr).astype(int)])
    side = np.where(trades.side.to_numpy() == "short", -1.0, 1.0)
    res = side * (xp / ep - 1)
    res[~(np.isfinite(er) & np.isfinite(xr))] = np.nan
    return res


# ----------------------------------------------------------------------------- statistics
def trimmed_mean(x, p=0.10):
    x = np.sort(np.asarray(x, dtype=float))
    x = x[np.isfinite(x)]
    k = int(math.floor(len(x) * p / 2))
    return float(x[k:len(x) - k].mean()) if len(x) - 2 * k > 0 else np.nan


def day_cluster_lb95(values, days, n_boot=2000, seed=7):
    """Day-clustered bootstrap 95% lower bound of the mean (resample signal dates)."""
    v = pd.DataFrame({"v": np.asarray(values, float), "d": np.asarray(days)})
    v = v[np.isfinite(v.v)]
    if len(v) < 2:
        return np.nan
    g = v.groupby("d").v.agg(["sum", "count"])
    s = g["sum"].to_numpy(); c = g["count"].to_numpy()
    m = len(s)
    if m < 2:
        return np.nan
    rng = np.random.default_rng(seed)
    means = np.empty(n_boot)
    for b in range(n_boot):
        ix = rng.integers(0, m, m)
        means[b] = s[ix].sum() / c[ix].sum()
    return float(np.percentile(means, 2.5))


def max_drawdown(trades, ret_col):
    """Equal-weight cohort curve: each trade's net return is spread evenly over its sessions and
    averaged across trades active that day; the curve compounds daily."""
    if len(trades) == 0:
        return np.nan
    add = {}
    cnt = {}
    for ed, xd, ret in zip(trades.entry_date.to_numpy(), trades.exit_date.to_numpy(), trades[ret_col].to_numpy()):
        days = pd.bdate_range(ed, xd)
        if len(days) == 0:
            days = pd.DatetimeIndex([pd.Timestamp(ed)])
        per = ret / len(days)
        for d in days:
            add[d] = add.get(d, 0.0) + per
            cnt[d] = cnt.get(d, 0) + 1
    s = pd.Series({d: add[d] / cnt[d] for d in add}).sort_index()
    eq = (1 + s).cumprod()
    return float((eq / eq.cummax() - 1).min())


def trade_stats(trades, ret_col, days_col="date"):
    x = trades[ret_col].to_numpy(float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return {"trades": 0}
    wins = x[x > 0]; losses = x[x <= 0]
    q = trades.assign(q=pd.PeriodIndex(pd.to_datetime(trades[days_col]), freq="Q")).groupby("q")[ret_col].agg(["mean", "count"])
    return {
        "trades": int(len(x)),
        "signal_days": int(pd.Series(trades[days_col]).nunique()),
        "mean": float(np.mean(x)),
        "median": float(np.median(x)),
        "trim10_mean": trimmed_mean(x, 0.10),
        "win_rate": float((x > 0).mean()),
        "avg_win": float(wins.mean()) if len(wins) else np.nan,
        "avg_loss": float(losses.mean()) if len(losses) else np.nan,
        "profit_factor": float(wins.sum() / -losses.sum()) if len(losses) and losses.sum() < 0 else np.nan,
        "avg_hold_sessions": float(trades.sessions.mean()),
        "quarters": int(len(q)),
        "positive_quarters": int((q["mean"] > 0).sum()),
        "share_positive_quarters": float((q["mean"] > 0).mean()),
        "quarterly": {str(k): {"mean": float(v["mean"]), "trades": int(v["count"])} for k, v in q.iterrows()},
    }


def mde_ir(n_clusters):
    """Minimum detectable information ratio at 80% power, two-sided 5%: 2.80 / sqrt(N clusters)."""
    return float(2.80 / math.sqrt(n_clusters)) if n_clusters and n_clusters > 0 else np.nan


def mde_pretest(panel, n_signal_days, hold_days=5, arm="primary", entry="close", exit="hold", side="long",
                sample_per_day=50, seed=11):
    """Pre-test MDE from dev data only: dispersion of daily cohort returns of random eligible baskets.
    Uses no candidate returns."""
    if panel.window != "dev":
        raise ValueError("MDE must be computed on dev data only")
    start, end = WINDOWS["dev"]
    el = eligible_universe(panel, arm, start, end)
    df = panel.df
    rng = np.random.default_rng(seed)
    pools = pd.Series(el).groupby(df.date.to_numpy()[el]).apply(np.asarray)
    picks = [rng.choice(pools[d], min(sample_per_day, len(pools[d])), replace=False) for d in pools.index]
    rows = np.concatenate(picks)
    cand = normalize_candidates(pd.DataFrame({"date": df.date.to_numpy()[rows], "symbol": df.symbol.to_numpy()[rows],
                                              "side": side, "entry": entry, "exit": exit, "hold_days": hold_days}))
    sim = simulate(panel, cand, rows)
    sim = sim[sim.valid]
    daily = sim.groupby("date").gross.mean()
    sd = float(daily.std(ddof=1))
    ir = mde_ir(n_signal_days)
    return {"n_signal_days": int(n_signal_days), "mde_ir": ir, "underpowered": bool(ir > 0.8),
            "daily_cohort_sd": sd, "mde_excess_per_trade": ir * sd,
            "note": "MDE IR = 2.80/sqrt(N signal-day clusters); underpowered if > 0.8"}


# ----------------------------------------------------------------------------- random control
def _spec_key(side, entry, exit_, hold, stop):
    return (side, entry, exit_, int(hold), None if pd.isna(stop) else round(float(stop), 10))


def _trade_specs(trades):
    return [_spec_key(a, b, c, d, e) for a, b, c, d, e in
            zip(trades.side, trades.entry, trades.exit, trades.hold_days, trades.stop_pct)]


def universe_sims(panel, trades, arm):
    """Simulate every eligible row once per distinct trade spec. Returns (eligible rows, {spec: Series})."""
    df = panel.df
    start, end = WINDOWS[panel.window]
    el = eligible_universe(panel, arm, start, end)
    out = {}
    for sp in set(_trade_specs(trades)):
        side, entry, exit_, hold, stop = sp
        cand = normalize_candidates(pd.DataFrame({"date": df.date.to_numpy()[el], "symbol": df.symbol.to_numpy()[el],
                                                  "side": side, "entry": entry, "exit": exit_, "hold_days": hold,
                                                  "stop_pct": np.nan if stop is None else stop}))
        sim = simulate(panel, cand, el)
        out[sp] = pd.Series(np.where(sim.valid.to_numpy(), sim.gross.to_numpy(), np.nan), index=el)
    return el, out


def random_control(panel, trades, arm="primary", n_seeds=200, seed0=1000, sims=None):
    """Same-date random control: on each signal date draw as many names as the strategy traded that date
    with the same side / entry / exit / hold / stop, from the same eligible universe."""
    df = panel.df
    el, sims = sims if sims is not None else universe_sims(panel, trades, arm)
    pools = {d: g.to_numpy() for d, g in pd.Series(el, index=df.date.to_numpy()[el]).groupby(level=0)}
    t = trades[["date"]].copy()
    t["spec"] = _trade_specs(trades)
    groups = [(np.datetime64(d), sp, len(g)) for (d, sp), g in t.groupby(["date", "spec"])]
    means = np.full(n_seeds, np.nan)
    for i, sd in enumerate(range(seed0, seed0 + n_seeds)):
        rng = np.random.default_rng(sd)
        tot = 0.0; cnt = 0
        for d, sp, k in groups:
            pool = pools.get(d)
            if pool is None or len(pool) == 0:
                continue
            pick = rng.choice(pool, k, replace=len(pool) < k)
            g = sims[sp].reindex(pick).to_numpy()
            g = g[np.isfinite(g)]
            tot += g.sum(); cnt += len(g)
        means[i] = tot / cnt if cnt else np.nan
    return means


def ew_universe(panel, trades, arm, sims=None):
    df = panel.df
    el, sims = sims if sims is not None else universe_sims(panel, trades, arm)
    out = np.full(len(trades), np.nan)
    dates = df.date.to_numpy()
    specs = _trade_specs(trades)
    for sp, s in sims.items():
        m = pd.Series(s.to_numpy(), index=dates[s.index.to_numpy()]).groupby(level=0).mean()
        mask = np.array([x == sp for x in specs])
        out[mask] = m.reindex(trades.date.to_numpy()[mask]).to_numpy()
    return out


# ----------------------------------------------------------------------------- study runner
def run_study(panel: Panel, candidates: pd.DataFrame, arm="primary", n_seeds=200,
              r_equiv=None, label="study", n_boot=2000):
    """Run one candidate set through the harness on the panel's window.

    r_equiv: optional fixed risk fraction used as R when trades have no stop (per-study equivalent for 0.2R).
    """
    if arm not in ARMS:
        raise ValueError("arm must be 'primary' or 'sens1m'")
    start, end = WINDOWS[panel.window]
    cand = normalize_candidates(candidates)
    n_in = len(cand)
    cand = cand[(cand.date >= start) & (cand.date <= end)].reset_index(drop=True)
    rows = panel.rows_for(cand.symbol, cand.date)
    found = np.isfinite(rows)
    df = panel.df
    rr = np.where(found, rows, 0).astype(int)
    em = eligibility_mask(df, arm)
    elig = np.zeros(len(cand), dtype=bool)
    elig[found] = em[rr[found]]
    use = found & elig
    c2 = cand[use].reset_index(drop=True)
    sim = simulate(panel, c2, rows[use])
    trades = sim[sim.valid].reset_index(drop=True)
    trades["spy"] = spy_returns(panel, trades)
    for sz in ORDER_SIZES:
        for st, mult in STRESS.items():
            trades["net_" + sz + "_" + st] = trades.gross - mult * trades["cost_" + sz]
    prim = "net_" + PRIMARY_SIZE + "_1x"
    res = {
        "label": label, "window": panel.window, "window_dates": [str(start.date()), str(end.date())],
        "arm": arm, "arm_label": ARM_LABEL[arm],
        "candidates_in": int(n_in), "candidates_in_window": int(len(cand)),
        "dropped_not_found": int((~found).sum()), "dropped_ineligible": int((found & ~elig).sum()),
        "dropped_incomplete_exit": int(sim.incomplete.sum()), "dropped_no_entry": int((~sim.valid & ~sim.incomplete).sum()),
        "delisted_exits": int((trades.exit_reason == "delisted_last_close").sum()),
        "stop_exits": int((trades.exit_reason == "stop").sum()),
        "costmodel_sha256": costmodel_sha256(),
    }
    res["gross"] = trade_stats(trades, "gross")
    res["net"] = {}
    for sz in ORDER_SIZES:
        for st in STRESS:
            s = trade_stats(trades, "net_" + sz + "_" + st)
            s.pop("quarterly", None)
            res["net"][sz + "_" + st] = s
    res["net_primary_quarterly"] = trade_stats(trades, prim).get("quarterly", {})
    res["cost_roundtrip_mean"] = {sz: float(trades["cost_" + sz].mean()) if len(trades) else np.nan for sz in ORDER_SIZES}
    if len(trades) and trades.R.notna().any():
        res["expectancy_R"] = float((trades[prim] / trades.R).mean()); res["R_source"] = "stop_pct"
    elif len(trades) and r_equiv:
        res["expectancy_R"] = float(trades[prim].mean() / r_equiv); res["R_source"] = "r_equiv=" + str(r_equiv)
    else:
        res["expectancy_R"] = None; res["R_source"] = "none (no stop and no r_equiv)"
    res["lb95_net_primary"] = day_cluster_lb95(trades[prim], trades.date, n_boot) if len(trades) else np.nan
    res["lb95_gross"] = day_cluster_lb95(trades.gross, trades.date, n_boot) if len(trades) else np.nan
    res["max_drawdown_net_primary"] = max_drawdown(trades, prim) if len(trades) else np.nan
    if len(trades):
        sims = universe_sims(panel, trades, arm)
        rc = random_control(panel, trades, arm, n_seeds, sims=sims)
        res["random_control"] = {"seeds": int(n_seeds), "mean": float(np.nanmean(rc)),
                                 "p95": float(np.nanpercentile(rc, 95)),
                                 "excess_vs_random": float(trades.gross.mean() - np.nanmean(rc)),
                                 "strategy_pctile_vs_random": float((rc < trades.gross.mean()).mean())}
        ew = ew_universe(panel, trades, arm, sims=sims)
        trades["ew"] = ew
        ex_ew = trades.gross - trades.ew
        res["ew_universe_control"] = {"mean": float(np.nanmean(ew)), "excess_vs_ew": float(np.nanmean(ex_ew)),
                                      "median_excess": float(np.nanmedian(ex_ew)),
                                      "trim10_excess": trimmed_mean(ex_ew, 0.10)}
        res["spy"] = {"mean": float(trades.spy.mean()), "excess_vs_spy": float((trades.gross - trades.spy).mean())}
    yrs = sorted(pd.to_datetime(trades.date).dt.year.unique()) if len(trades) else []
    res["coverage_tags"] = {int(y): {"delisted_coverage_lower_bound": COVERAGE.get(int(y)),
                                     "tag": "FLAG: delisted coverage < 90%" if int(y) in FLAGGED_DEV_YEARS else "ok"}
                            for y in yrs}
    if len(trades):
        ty = pd.to_datetime(trades.date).dt.year
        res["by_year_gross"] = {int(y): {"trades": int((ty == y).sum()), "mean_gross": float(trades.gross[ty == y].mean()),
                                         "mean_net_primary": float(trades[prim][ty == y].mean())} for y in yrs}
        unflag = ~ty.isin(FLAGGED_DEV_YEARS)
        if panel.window == "dev" and unflag.any() and (~unflag).any():
            res["diagnostic_excluding_flagged_years"] = {"trades": int(unflag.sum()),
                                                         "mean_gross": float(trades.gross[unflag].mean()),
                                                         "mean_net_primary": float(trades[prim][unflag].mean()),
                                                         "note": "diagnostic only, not a selection rule"}
    if panel.window == "dev" and len(trades):
        nd = trades.date.nunique()
        ir = mde_ir(nd)
        res["mde"] = {"signal_days": int(nd), "mde_ir": ir, "underpowered": bool(ir > 0.8)}
    if panel.window == "test" and len(trades):
        m = (trades.date >= RECENT_SLICE[0]) & (trades.date <= RECENT_SLICE[1])
        sub = trades[m]
        res["recent_slice_jul2025_nov2026"] = {
            "trades": int(len(sub)), "mean_gross": float(sub.gross.mean()) if len(sub) else np.nan,
            "mean_net_primary": float(sub[prim].mean()) if len(sub) else np.nan,
            "mean_net_primary_2x": float(sub["net_" + PRIMARY_SIZE + "_2x"].mean()) if len(sub) else np.nan}
    res["pass_bar"] = pass_bar(res)
    return res, trades


# ----------------------------------------------------------------------------- pass bar
def pass_bar(res, min_trades=150, min_expectancy_R=0.2, min_edge=0.004):
    g = res.get("gross", {})
    n = g.get("trades", 0)
    net = res.get("net", {})
    checks = {}
    checks["trades >= 150"] = bool(n >= min_trades)
    er = res.get("expectancy_R")
    checks["expectancy >= +0.2R"] = bool(er is not None and er >= min_expectancy_R)
    lb = res.get("lb95_net_primary", np.nan)
    checks["day-clustered LB95 (net $10k) > 0"] = bool(np.isfinite(lb) and lb > 0)
    m2 = net.get(PRIMARY_SIZE + "_2x", {}).get("mean", np.nan)
    checks["positive at 2x cost ($10k)"] = bool(np.isfinite(m2) and m2 > 0)
    spq = net.get(PRIMARY_SIZE + "_1x", {}).get("share_positive_quarters", 0)
    checks["positive in most quarters (net $10k)"] = bool(spq > 0.5)
    mg = g.get("mean", np.nan)
    checks["gross edge >= 0.40%"] = bool(np.isfinite(mg) and mg >= min_edge)
    xs = res.get("spy", {}).get("excess_vs_spy", np.nan)
    checks["excess over SPY >= 0.40%"] = bool(np.isfinite(xs) and xs >= min_edge)
    xr = res.get("random_control", {}).get("excess_vs_random", np.nan)
    checks["excess over same-date random >= 0.40%"] = bool(np.isfinite(xr) and xr >= min_edge)
    passed = all(checks.values())
    if res.get("arm") != "primary":
        verdict = "SENSITIVITY, NO-RESCUE (cannot rescue a failed primary)"
    else:
        verdict = "PASS" if passed else "FAIL"
    return {"checks": checks, "all_pass": passed, "verdict": verdict}


# ----------------------------------------------------------------------------- reporting
def _pct(x, d=3):
    if x is None:
        return "n/a"
    try:
        return "n/a" if not np.isfinite(x) else f"{100 * x:.{d}f}%"
    except TypeError:
        return "n/a"


def summary_markdown(res):
    L = []
    L.append(f"## {res['label']} - window {res['window']} ({res['window_dates'][0]}..{res['window_dates'][1]})")
    L.append(f"- Arm: {res['arm_label']}")
    if res["window"] == "dev":
        L.append("- Coverage tags (delisted coverage lower bound, ADDENDUM-coverage.md): " +
                 ", ".join(f"{y} {100 * COVERAGE[y]:.1f}% FLAG" for y in FLAGGED_DEV_YEARS) + "; 2020 ok")
    else:
        L.append("- Coverage tags: " + ", ".join(f"{y} {v['tag']}" for y, v in res["coverage_tags"].items()))
    L.append(f"- Candidates: {res['candidates_in']} in, {res['dropped_not_found']} not found, "
             f"{res['dropped_ineligible']} ineligible, {res['dropped_incomplete_exit']} incomplete exits, "
             f"{res['dropped_no_entry']} no entry; delisted exits {res['delisted_exits']}, stop exits {res['stop_exits']}")
    g = res["gross"]
    if g.get("trades", 0) == 0:
        L.append("- No trades.")
        return "\n".join(L)
    L.append("")
    L.append("| line | trades | mean | median | trim10 mean | win rate | avg win | avg loss | PF | +quarters |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")

    def row(name, s):
        pf = s["profit_factor"]
        L.append(f"| {name} | {s['trades']} | {_pct(s['mean'])} | {_pct(s['median'])} | {_pct(s['trim10_mean'])} | "
                 f"{s['win_rate']:.3f} | {_pct(s['avg_win'])} | {_pct(s['avg_loss'])} | {'n/a' if not np.isfinite(pf) else f'{pf:.2f}'} | "
                 f"{s['positive_quarters']}/{s['quarters']} |")
    row("gross", g)
    for sz in ORDER_SIZES:
        for st in STRESS:
            tag = f"net ${sz} {st}" + (" (PRIMARY)" if sz == PRIMARY_SIZE and st == "1x" else "") + \
                  (" (2x stress)" if st == "2x" else "")
            row(tag, res["net"][sz + "_" + st])
    L.append("")
    L.append("- Mean round-trip cost: " + ", ".join(f"${k} {_pct(v)}" for k, v in res["cost_roundtrip_mean"].items()))
    er = res["expectancy_R"]
    L.append(f"- Expectancy: {'n/a' if er is None else f'{er:.3f}'} R ({res['R_source']})")
    L.append(f"- Day-clustered LB95: net $10k {_pct(res['lb95_net_primary'])}, gross {_pct(res['lb95_gross'])}")
    L.append(f"- Max drawdown (net $10k cohort curve): {_pct(res['max_drawdown_net_primary'], 1)}; avg hold {g['avg_hold_sessions']:.2f} sessions; signal days {g['signal_days']}")
    rc = res.get("random_control")
    if rc:
        L.append(f"- Same-date random control ({rc['seeds']} seeds): mean {_pct(rc['mean'])}, 95th pct {_pct(rc['p95'])}; "
                 f"gross excess vs random {_pct(rc['excess_vs_random'])}; strategy percentile {rc['strategy_pctile_vs_random']:.3f}")
        e = res["ew_universe_control"]
        L.append(f"- Equal-weight same-date universe: mean {_pct(e['mean'])}, excess {_pct(e['excess_vs_ew'])}, "
                 f"median excess {_pct(e['median_excess'])}, trim10 excess {_pct(e['trim10_excess'])}")
        L.append(f"- SPY same timing: mean {_pct(res['spy']['mean'])}, gross excess vs SPY {_pct(res['spy']['excess_vs_spy'])}")
    if "mde" in res:
        m = res["mde"]
        L.append(f"- MDE IR {m['mde_ir']:.3f} over {m['signal_days']} signal days" + (" - UNDERPOWERED (> 0.8)" if m["underpowered"] else ""))
    if "diagnostic_excluding_flagged_years" in res:
        d = res["diagnostic_excluding_flagged_years"]
        L.append(f"- Diagnostic excluding flagged 2016-2019 (not a selection rule): trades {d['trades']}, gross {_pct(d['mean_gross'])}, net $10k {_pct(d['mean_net_primary'])}")
    if "by_year_gross" in res:
        L.append("- By year: " + "; ".join(
            f"{y}{' FLAG' if y in FLAGGED_DEV_YEARS else ''}: n={v['trades']} gross {_pct(v['mean_gross'])} net {_pct(v['mean_net_primary'])}"
            for y, v in res["by_year_gross"].items()))
    if "recent_slice_jul2025_nov2026" in res:
        s = res["recent_slice_jul2025_nov2026"]
        L.append(f"- Jul 2025-Nov 2026 slice: trades {s['trades']}, gross {_pct(s['mean_gross'])}, net $10k {_pct(s['mean_net_primary'])}, 2x {_pct(s['mean_net_primary_2x'])}")
    pb = res["pass_bar"]
    L.append("")
    L.append(f"**Verdict: {pb['verdict']}**")
    for k, v in pb["checks"].items():
        L.append(f"- {'PASS' if v else 'FAIL'}: {k}")
    return "\n".join(L)
