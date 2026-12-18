#!/usr/bin/env python3
"""RSI(2) ETF pullback swing entry study (paper only, simulated money). Implements PREREG.md in this folder.

Usage:
  python3 study.py fetch-dev                 # Yahoo adjusted daily, 2003-01-01..2016-01-29
  python3 study.py fetch-test                # Alpaca SIP daily (feed=sip, adjustment=all), 2015-01-01..2026-12-18
  python3 study.py run dev|test              # simulate the 6 registered variants, write results_<window>.csv etc.
Data caches live outside the repo in $RSI2_DATA (default /workspace/rsi2-study). Alpaca keys are read from env only.
"""
import os, sys, json
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("RSI2_DATA", "/workspace/rsi2-study")
SYMS = ["SPY", "QQQ", "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU"]
VARIANTS = {  # id: (rsi threshold or None for control, time-exit cap)
    "V1": (10, 10), "C10": (None, 10), "V2": (5, 10), "V3": (15, 10), "V4": (10, 5), "C5": (None, 5)}
CONTROL_OF = {"V1": "C10", "V2": "C10", "V3": "C10", "V4": "C5"}
WINDOWS = {"dev": ("2005-01-01", "2015-12-31"), "test": ("2016-01-01", "2026-11-30")}
COSTS = (0.0005, 0.0010)
SEED, NBOOT = 20261218, 10000


def fetch_dev():
    import yfinance as yf
    d = yf.download(SYMS, start="2003-01-01", end="2016-01-30", auto_adjust=True, progress=False,
                    group_by="ticker", threads=False)
    d.to_pickle(os.path.join(DATA, "yahoo_dev.pkl"))
    print("saved yahoo_dev.pkl", d.shape)


def fetch_test():
    import urllib.request, urllib.parse
    key, sec = os.environ["ALPACA_API_KEY_ID"], os.environ["ALPACA_API_SECRET_KEY"]
    out, tok = {}, None
    while True:
        p = dict(symbols=",".join(SYMS), timeframe="1Day", start="2015-01-01T00:00:00Z",
                 end="2026-12-18T04:00:00Z", limit=10000, feed="sip", adjustment="all")
        if tok:
            p["page_token"] = tok
        req = urllib.request.Request("https://data.alpaca.markets/v2/stocks/bars?" + urllib.parse.urlencode(p),
                                     headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": sec})
        o = json.load(urllib.request.urlopen(req, timeout=60))
        for s, b in (o.get("bars") or {}).items():
            out.setdefault(s, []).extend(b)
        tok = o.get("next_page_token")
        if not tok:
            break
    frames = {}
    for s, b in out.items():
        df = pd.DataFrame(b)
        df.index = pd.to_datetime(df["t"]).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
        frames[s] = df.rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})[
            ["Open", "High", "Low", "Close", "Volume"]]
    d = pd.concat(frames, axis=1)
    d.to_pickle(os.path.join(DATA, "alpaca_sip_test.pkl"))
    print("saved alpaca_sip_test.pkl", d.shape)


def load(window):
    f = "yahoo_dev.pkl" if window == "dev" else "alpaca_sip_test.pkl"
    d = pd.read_pickle(os.path.join(DATA, f))
    return {s: d[s].dropna(subset=["Open", "High", "Low", "Close"]).astype(float) for s in SYMS}


def indicators(df):
    c, h, l = df["Close"], df["High"], df["Low"]
    df = df.copy()
    df["sma200"] = c.rolling(200).mean()
    df["sma5"] = c.rolling(5).mean()
    dlt = c.diff()
    up, dn = dlt.clip(lower=0), (-dlt).clip(lower=0)
    au = up.ewm(alpha=1 / 2, adjust=False, min_periods=2).mean()
    ad = dn.ewm(alpha=1 / 2, adjust=False, min_periods=2).mean()
    # ewm from the first value differs from Wilder's SMA seed only at the very start (warm-up years), negligible later
    rs = au / ad
    df["rsi2"] = 100 - 100 / (1 + rs)
    df.loc[(ad == 0) & au.notna(), "rsi2"] = 100.0
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    return df


def wilder_seed_fix(df):
    """Recompute RSI(2) and ATR(14) with the classic simple-average seed (Wilder)."""
    c, h, l = df["Close"].values, df["High"].values, df["Low"].values
    n = len(c)
    d = np.diff(c, prepend=np.nan)
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    rsi = np.full(n, np.nan)
    if n > 3:
        au, ad = np.nanmean(up[1:3]), np.nanmean(dn[1:3])
        rsi[2] = 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)
        for i in range(3, n):
            au = (au * 1 + up[i]) / 2
            ad = (ad * 1 + dn[i]) / 2
            rsi[i] = 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)
    pc = np.concatenate([[np.nan], c[:-1]])
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    tr[0] = h[0] - l[0]
    atr = np.full(n, np.nan)
    if n > 15:
        atr[14] = tr[1:15].mean()
        for i in range(15, n):
            atr[i] = (atr[i - 1] * 13 + tr[i]) / 14
    df = df.copy()
    df["rsi2"], df["atr14"] = rsi, atr
    return df


def simulate(sym, df, thr, cap, start, end):
    o, h, l, c = (df[k].values for k in ("Open", "High", "Low", "Close"))
    sma200, sma5, rsi, atr = (df[k].values for k in ("sma200", "sma5", "rsi2", "atr14"))
    dates = df.index
    n = len(df)
    trades = []
    busy_until = -1  # last session index on which the symbol is still held at the open
    for t in range(n - 1):
        sd = dates[t]
        if sd < pd.Timestamp(start) or sd > pd.Timestamp(end):
            continue
        if not (np.isfinite(sma200[t]) and np.isfinite(atr[t]) and np.isfinite(rsi[t])):
            continue
        if not c[t] > sma200[t]:
            continue
        if thr is not None and not rsi[t] < thr:
            continue
        e = t + 1
        if e <= busy_until:
            continue
        entry = o[e]
        R = 1.5 * atr[t]
        stop = entry - R
        exit_px, reason, x = None, None, None
        sched = None  # reason scheduled for exit at next open
        d = e
        while d < n:
            if d > e:
                if o[d] <= stop:
                    exit_px, reason, x = o[d], "stop_gap", d
                    break
                if sched:
                    exit_px, reason, x = o[d], sched, d
                    break
            if l[d] <= stop:
                exit_px, reason, x = stop, "stop", d
                break
            if c[d] > sma5[d]:
                sched = "sma5"
            if d - e + 1 >= cap and sched is None:
                sched = "time"
            d += 1
        if exit_px is None:
            exit_px, reason, x = c[n - 1], "end_of_data", n - 1
            busy_until = n
        else:
            # exit at open of x frees the symbol at that open; intraday stop keeps it busy through session x
            busy_until = x - 1 if reason in ("sma5", "time", "stop_gap") else x
        trades.append(dict(symbol=sym, signal_date=sd.date().isoformat(), entry_date=dates[e].date().isoformat(),
                           exit_date=dates[x].date().isoformat(), entry=entry, stop=stop, exit=exit_px, R=R,
                           reason=reason, hold_sessions=x - e + (0 if reason in ("sma5", "time", "stop_gap") else 1)))
    return trades


def net_r(tr, cost):
    return (tr["exit"] * (1 - cost) - tr["entry"] * (1 + cost)) / tr["R"]


def cluster_boot(days, vals, rng):
    ud, inv = np.unique(days, return_inverse=True)
    s = np.bincount(inv, weights=vals, minlength=len(ud))
    k = np.bincount(inv, minlength=len(ud))
    idx = rng.integers(0, len(ud), size=(NBOOT, len(ud)))
    means = s[idx].sum(1) / k[idx].sum(1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def diff_boot(a, b, rng):
    """Day-clustered bootstrap of mean(a) - mean(b), resampling signal days jointly."""
    days = np.union1d(a["signal_date"].values, b["signal_date"].values)
    def agg(df):
        g = df.groupby("signal_date")["r05"]
        s = g.sum().reindex(days, fill_value=0).values
        k = g.count().reindex(days, fill_value=0).values
        return s, k
    sa, ka = agg(a); sb, kb = agg(b)
    idx = rng.integers(0, len(days), size=(NBOOT, len(days)))
    with np.errstate(invalid="ignore", divide="ignore"):
        dd = sa[idx].sum(1) / ka[idx].sum(1) - sb[idx].sum(1) / kb[idx].sum(1)
    dd = dd[np.isfinite(dd)]
    return float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))


def quarters(start, end):
    return [str(p) for p in pd.period_range(start, end, freq="Q")]


def run(window):
    start, end = WINDOWS[window]
    data = {s: wilder_seed_fix(indicators(load(window)[s])) for s in SYMS}
    cover = {s: dict(first=str(d.index.min().date()), last=str(d.index.max().date()), sessions=len(d)) for s, d in data.items()}
    # missing sessions vs SPY calendar
    cal = data["SPY"].index
    cover_missing = {s: int(len(cal.difference(d.index))) for s, d in data.items()}
    allt = []
    for vid, (thr, cap) in VARIANTS.items():
        for s in SYMS:
            for tr in simulate(s, data[s], thr, cap, start, end):
                tr["variant"] = vid
                allt.append(tr)
    T = pd.DataFrame(allt)
    for cst, col in zip(COSTS, ("r05", "r10")):
        T[col] = [net_r(r, cst) for r in T.to_dict("records")]
    T["quarter"] = pd.PeriodIndex(pd.to_datetime(T["signal_date"]), freq="Q").astype(str)
    T.to_csv(os.path.join(HERE, f"trades_{window}.csv"), index=False, float_format="%.6f")
    rng = np.random.default_rng(SEED)
    qs = quarters(start, end)
    rows, qrows = [], []
    for vid in VARIANTS:
        v = T[T.variant == vid]
        lo, hi = cluster_boot(v.signal_date.values, v.r05.values, rng)
        qmean = v.groupby("quarter")["r05"].mean().reindex(qs)
        npos = int((qmean > 0).sum())
        for q in qs:
            qrows.append(dict(variant=vid, quarter=q, trades=int((v.quarter == q).sum()),
                              exp_r05=None if pd.isna(qmean[q]) else round(float(qmean[q]), 4)))
        rec = v[(v.signal_date >= "2025-07-01") & (v.signal_date <= "2026-11-30")]
        row = dict(variant=vid, trades=len(v), exp_r05=v.r05.mean(), exp_r10=v.r10.mean(), ci_lo=lo, ci_hi=hi,
                   win_rate=float((v.r05 > 0).mean()), quarters_pos=npos, quarters_total=len(qs),
                   quarters_with_trades=int(qmean.notna().sum()),
                   stop_exits=int(v.reason.isin(["stop", "stop_gap"]).sum()), end_of_data=int((v.reason == "end_of_data").sum()),
                   avg_hold=float(v.hold_sessions.mean()),
                   recent_trades=len(rec) if window == "test" else None,
                   recent_exp_r05=float(rec.r05.mean()) if window == "test" and len(rec) else None)
        if vid in CONTROL_OF:
            ctl = T[T.variant == CONTROL_OF[vid]]
            row["control"] = CONTROL_OF[vid]
            row["vs_control"] = float(v.r05.mean() - ctl.r05.mean())
            dlo, dhi = diff_boot(v, ctl, rng)
            row["vs_control_ci_lo"], row["vs_control_ci_hi"] = dlo, dhi
        rows.append(row)
    S = pd.DataFrame(rows)
    # neighbor stability and pass bar (test only decides)
    exp = dict(zip(S.variant, S.exp_r05))
    neigh = {"V1": ["V2", "V3", "V4"], "V2": ["V1"], "V3": ["V1"], "V4": ["V1"]}
    verdicts = {}
    for _, r in S.iterrows():
        vid = r.variant
        if vid not in neigh:
            continue
        checks = {
            "n>=150": r.trades >= 150,
            "exp>=0.20R": r.exp_r05 >= 0.20,
            "ci_lo>0": r.ci_lo > 0,
            "exp>0@0.10%": r.exp_r10 > 0,
            "most_quarters": r.quarters_pos > len(qs) / 2,
            "neighbors>0": all(exp[m] > 0 for m in neigh[vid]),
        }
        if window == "test":
            checks["recent>0"] = (r.recent_exp_r05 is not None) and r.recent_exp_r05 > 0
            checks["beats_control"] = r.vs_control > 0
        verdicts[vid] = dict(checks={k: bool(x) for k, x in checks.items()},
                             verdict="PASS" if all(checks.values()) else "FAIL",
                             failed=[k for k, x in checks.items() if not x])
    S.to_csv(os.path.join(HERE, f"results_{window}.csv"), index=False, float_format="%.4f")
    pd.DataFrame(qrows).to_csv(os.path.join(HERE, f"quarters_{window}.csv"), index=False)
    json.dump(dict(window=window, start=start, end=end, coverage=cover, missing_vs_spy=cover_missing, verdicts=verdicts),
              open(os.path.join(HERE, f"summary_{window}.json"), "w"), indent=1)
    pd.set_option("display.width", 250)
    print(S.to_string())
    print(json.dumps(verdicts, indent=1))
    print("missing vs SPY:", cover_missing)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "fetch-dev":
        fetch_dev()
    elif cmd == "fetch-test":
        fetch_test()
    elif cmd == "run":
        run(sys.argv[2])
