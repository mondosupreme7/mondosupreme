#!/usr/bin/env python3
"""SetupAlpha Bollinger pullback on point-in-time S&P 500 (paper-only study).

Pipeline (one script):
  python3 study.py assemble-dev   # gather Yahoo v8 dev bars (2003-01-02..2016-01-29) from existing caches, list gaps
  python3 study.py fetch-dev      # Yahoo v8 chart API for the gaps (never yfinance); checkpoints per symbol
  python3 study.py screen         # dev screen 2005-2015 for P0..P3 at 0.05/0.10/0.15% per side
The test window (2016+) is only run if the screen passes; no test command exists until then.
"""
import sys, os, json, glob, pickle, bisect, datetime, shutil
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
YD = os.path.join(DATA, "yahoo_dev")
HIST = "/workspace/stock-trader/dojidad-count/sp500_hist.csv"
CACHES_JSON = "/workspace/stock-trader/dojidad-count/yahoo"
CACHES_PKL = "/workspace/rubber-band/data/dev_chart"
DEV = ("2005-01-01", "2015-12-31")
DEV_END_BAR = "2016-01-29"   # bars after dev only close dev trades
COSTS = [0.0005, 0.0010, 0.0015]


def ysym(t):
    return t.replace(".", "-")


def load_hist():
    h = pd.read_csv(HIST)
    dates = h.date.tolist()
    snaps = [set(x.split(",")) for x in h.tickers]
    return dates, snaps


def members_between(a, b):
    dates, snaps = load_hist()
    s = set()
    # include the snapshot in force at a
    k0 = max(bisect.bisect_right(dates, a) - 1, 0)
    for d, sn in zip(dates[k0:], snaps[k0:]):
        if d <= b:
            s |= sn
    return s


def parse_yahoo_json(o):
    res = (o or {}).get("chart", {}).get("result") if isinstance(o, dict) else None
    if not res or not res[0].get("timestamp"):
        return None
    r = res[0]
    q = r["indicators"]["quote"][0]
    idx = pd.to_datetime([datetime.datetime.fromtimestamp(t, datetime.UTC).date() for t in r["timestamp"]])
    adj = r["indicators"].get("adjclose", [{}])[0].get("adjclose", q["close"])
    df = pd.DataFrame({"Open": q["open"], "High": q["high"], "Low": q["low"], "Close": q["close"],
                       "Adj Close": adj}, index=idx, dtype=float)
    return df[~df.index.duplicated(keep="last")]


def assemble_dev():
    os.makedirs(YD, exist_ok=True)
    syms = members_between("2003-01-01", DEV[1]) | {"SPY"}
    src = {}
    for t in sorted(syms):
        out = os.path.join(YD, f"{t}.json")
        if os.path.exists(out):
            src[t] = "cached"; continue
        y = os.path.join(CACHES_JSON, f"{ysym(t)}.json")
        if os.path.exists(y) and parse_yahoo_json(json.load(open(y))) is not None:
            shutil.copy(y, out); src[t] = "dojidad-count Yahoo v8 cache"; continue
        p = os.path.join(CACHES_PKL, f"{ysym(t)}.pkl")
        if os.path.exists(p):
            d = pickle.load(open(p, "rb"))
            if d.get("bars") is not None and len(d["bars"]):
                src[t] = "rubber-band Yahoo v8 cache (pkl)"; continue
        src[t] = None
    json.dump(src, open(os.path.join(DATA, "dev_sources_stage1.json"), "w"), indent=0)
    from collections import Counter
    print(len(syms), Counter(v for v in src.values()))


def fetch_dev():
    import urllib.request, urllib.error, time
    src = json.load(open(os.path.join(DATA, "dev_sources_stage1.json")))
    todo = [t for t, v in src.items() if v is None]
    st = {"ok": 0, "nodata": 0}
    for i, t in enumerate(todo):
        f = os.path.join(YD, f"{t}.json")
        if os.path.exists(f):
            continue
        # period2 = 2016-02-01: test-window prices are not downloaded for the screen
        u = (f"https://query1.finance.yahoo.com/v8/finance/chart/{ysym(t)}?period1=1041379200&period2=1454284800"
             "&interval=1d&events=div%2Csplit")
        tries = 0
        while True:
            try:
                o = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
                break
            except urllib.error.HTTPError as e:
                if e.code in (404, 400):
                    o = {"nodata": e.code}; break
                tries += 1; time.sleep(min(120, 10 * tries))
                if tries > 8: raise
            except Exception:
                tries += 1; time.sleep(min(60, 5 * tries))
                if tries > 8: raise
        json.dump(o, open(f, "w"))
        st["ok" if parse_yahoo_json(o) is not None else "nodata"] += 1
        time.sleep(0.3)
    print("done", st)


def load_bars(t):
    f = os.path.join(YD, f"{t}.json")
    df = None
    if os.path.exists(f):
        df = parse_yahoo_json(json.load(open(f)))
    else:
        p = os.path.join(CACHES_PKL, f"{ysym(t)}.pkl")
        if os.path.exists(p):
            b = pickle.load(open(p, "rb")).get("bars")
            if b is not None and len(b):
                df = b[["Open", "High", "Low", "Close", "Adj Close"]].astype(float)
                df = df[~df.index.duplicated(keep="last")]
    if df is None:
        return None
    df = df[df.index <= DEV_END_BAR]
    df = df.dropna(subset=["Open", "High", "Low", "Close", "Adj Close"])
    df = df[(df.Close > 0) & (df["Adj Close"] > 0)]
    if len(df) == 0:
        return None
    k = df["Adj Close"] / df["Close"]
    out = pd.DataFrame({"o": df.Open * k, "h": df.High * k, "l": df.Low * k, "c": df["Adj Close"]})
    return out


def wilder_rsi2(c):
    d = np.diff(c, prepend=np.nan)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    n = len(c); au = np.full(n, np.nan); ad = np.full(n, np.nan)
    if n > 2:
        au[2] = (up[1] + up[2]) / 2; ad[2] = (dn[1] + dn[2]) / 2
        for i in range(3, n):
            au[i] = (au[i-1] + up[i]) / 2; ad[i] = (ad[i-1] + dn[i]) / 2
    with np.errstate(divide="ignore", invalid="ignore"):
        rsi = 100 - 100 / (1 + au / ad)
    rsi = np.where((ad == 0) & (au > 0), 100.0, rsi)
    rsi = np.where((ad == 0) & (au == 0), 50.0, rsi)
    return rsi


def wilder_atr(h, l, c, n=14):
    pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    tr[0] = h[0] - l[0]
    a = np.full(len(c), np.nan)
    if len(c) > n:
        a[n-1] = tr[:n].mean()
        for i in range(n, len(c)):
            a[i] = (a[i-1] * (n - 1) + tr[i]) / n
    return a


CORRUPT = []


def build_panel():
    spy = load_bars("SPY")
    cal = spy.index
    spy_rsi = pd.Series(wilder_rsi2(spy.c.values), index=cal)
    syms = sorted(members_between("2003-01-01", DEV[1]))
    P = {}
    for t in syms:
        b = load_bars(t)
        if b is None:
            continue
        b = b[b.index.isin(cal)]
        if len(b) < 5:
            continue
        flat = float(((b.o == b.h) & (b.h == b.l) & (b.l == b.c)).mean())
        if flat > 0.5:   # corrupt Yahoo series (stale repeated prints, impossible jumps): coverage gap
            CORRUPT.append((t, round(flat, 3)))
            continue
        P[t] = b
    return cal, spy, spy_rsi, P, syms


# ---------------- test window (2016+) ----------------
TEST = ("2016-01-01", "2026-11-30")
AT = os.path.join(DATA, "alpaca_test")
D7 = "/workspace/stock-trader/double7-count/split"
BACKFILL = "/workspace/stock-trader/breadth-count/alpaca_missing/split.json"
ALIAS = {"FB": "META"}   # FB renamed META 2022-06-09; Alpaca serves the history under META


def alpaca_fetch_test():
    """Fetch SPY and S&P members missing from the existing Alpaca SIP split caches (read-only; keys from env)."""
    import urllib.request, urllib.parse
    H = {"APCA-API-KEY-ID": os.environ["ALPACA_API_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_API_SECRET_KEY"]}
    S = {}
    for f in glob.glob(os.path.join(D7, "*.json")):
        S.update(json.load(open(f)))
    for k, v in json.load(open(BACKFILL)).items():
        S.setdefault(k, v)
    syms = study_missing = sorted(t for t in members_between("2015-01-01", "2026-12-31") if t not in S)
    syms = syms + ["SPY", "META"]
    out, tok = {}, None
    while True:
        p = dict(symbols=",".join(syms), timeframe="1Day", start="2016-01-04", end="2026-12-18", limit=10000,
                 feed="sip", adjustment="split")
        if tok:
            p["page_token"] = tok
        d = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://data.alpaca.markets/v2/stocks/bars?" + urllib.parse.urlencode(p), headers=H), timeout=90))
        for s_, b in (d.get("bars") or {}).items():
            out.setdefault(s_, []).extend([[x["t"][:10], x["o"], x["h"], x["l"], x["c"], x["v"]] for x in b])
        tok = d.get("next_page_token")
        if not tok:
            break
    os.makedirs(AT, exist_ok=True)
    json.dump(out, open(os.path.join(AT, "missing_fetch_split.json"), "w"))
    print("fetched", len(out), "of", len(syms))


def build_panel_test():
    S = {}
    for f in glob.glob(os.path.join(D7, "*.json")):
        S.update(json.load(open(f)))
    for k, v in json.load(open(BACKFILL)).items():
        S.setdefault(k, v)
    for k, v in json.load(open(os.path.join(AT, "missing_fetch_split.json"))).items():
        S.setdefault(k, v)
    for a, b_ in ALIAS.items():
        if a not in S and b_ in S:
            S[a] = S[b_]
    spy_rows = S["SPY"]
    cal = pd.to_datetime([x[0] for x in spy_rows])
    spy = pd.DataFrame({"o": [x[1] for x in spy_rows], "h": [x[2] for x in spy_rows], "l": [x[3] for x in spy_rows],
                        "c": [x[4] for x in spy_rows]}, index=cal, dtype=float)
    spy_rsi = pd.Series(wilder_rsi2(spy.c.values), index=cal)
    pos = {d: i for i, d in enumerate(cal)}
    member_of = membership_lookup()
    caldates = [str(d.date()) for d in cal]
    syms = sorted(members_between("2015-01-01", "2026-12-31"))
    P, notes = {}, {"reused_ticker_cut": [], "no_data": []}
    for t in syms:
        v = S.get(t)
        if not v:
            notes["no_data"].append(t); continue
        df = pd.DataFrame(v, columns=["d", "o", "h", "l", "c", "v"]).drop_duplicates("d")
        df.index = pd.to_datetime(df.d)
        df = df[["o", "h", "l", "c"]].astype(float)
        df = df[(df.c > 0) & df.index.isin(cal)]
        # reused tickers: split at gaps > 10 sessions; keep the segment overlapping this ticker's membership
        ix = [pos[d] for d in df.index]
        cuts = [k for k in range(1, len(ix)) if ix[k] - ix[k - 1] > 10]
        if cuts:
            bounds = [0] + cuts + [len(ix)]
            best, best_n = None, -1
            for a_, b2 in zip(bounds[:-1], bounds[1:]):
                seg = df.iloc[a_:b2]
                n_mem = sum(1 for d in seg.index if t in member_of(str(d.date())))
                if n_mem > best_n:
                    best, best_n = seg, n_mem
            notes["reused_ticker_cut"].append(t)
            df = best
        if len(df) >= 5:
            P[t] = df
    return cal, spy, spy_rsi, P, syms, notes


def indicators(b, sd_mult):
    c = b.c
    sma = {n: c.rolling(n).mean() for n in (20, 50, 100, 200)}
    sd = c.rolling(20).std(ddof=1)
    rsi = pd.Series(wilder_rsi2(c.values), index=c.index)
    atr = pd.Series(wilder_atr(b.h.values, b.l.values, c.values), index=c.index)
    ret200 = c / c.shift(200) - 1
    return dict(sma=sma, sd=sd, rsi=rsi, atr=atr, ret200=ret200, band=sma[20] - sd_mult * sd)


def membership_lookup():
    dates, snaps = load_hist()
    def m(d):
        k = bisect.bisect_right(dates, d) - 1
        return snaps[max(k, 0)]
    return m


def simulate(cal, spy_rsi, P, variant, member_of, window=None):
    """variant: dict(entry='limit'|'open', sd=2.5, spy_filter=True). Returns trades (one row per closed trade)."""
    sd_mult = variant.get("sd", 2.5)
    IND = {t: indicators(b, sd_mult) for t, b in P.items()}
    # align each symbol to calendar positions
    pos_of = {d: i for i, d in enumerate(cal)}
    A = {}
    for t, b in P.items():
        ix = np.array([pos_of[d] for d in b.index])
        I = IND[t]
        A[t] = dict(ix=ix, first=ix[0], last=ix[-1],
                    o=b.o.values, h=b.h.values, l=b.l.values, c=b.c.values,
                    sma200=I["sma"][200].values, sma50=I["sma"][50].values, sma100=I["sma"][100].values,
                    rsi=I["rsi"].values, atr=I["atr"].values, ret200=I["ret200"].values, band=I["band"].values,
                    row={g: j for j, g in enumerate(ix)})
    dates = [str(d.date()) for d in cal]
    memb = {i: member_of(dates[i]) for i in range(len(cal))}
    held = {}      # sym -> position
    pending_exit = set()
    trades = []
    orders_log = dict(orders=0, filled=0)
    w0, w1 = window or DEV
    start = bisect.bisect_left(dates, w0); end = bisect.bisect_right(dates, w1) - 1
    orders = []  # orders for today, decided at prior close
    for g in range(start, len(cal)):
        # 1. exits at open
        for t in list(pending_exit):
            p = held.get(t)
            if p is None:
                continue
            a = A[t]
            j = a["row"].get(g)
            if j is None:
                if g > a["last"]:
                    p["exit"] = a["c"][-1]; p["exit_g"] = a["last"]; p["why"] = "delist"
                    trades.append(p); del held[t]; pending_exit.discard(t)
                continue
            p["exit"] = a["o"][j]; p["exit_g"] = g; p["why"] = "rsi"
            trades.append(p); del held[t]; pending_exit.discard(t)
        # delisted while held without exit signal
        for t in list(held):
            a = A[t]
            if g > a["last"]:
                p = held.pop(t); pending_exit.discard(t)
                p["exit"] = a["c"][-1]; p["exit_g"] = a["last"]; p["why"] = "delist"
                trades.append(p)
        # 2. entries from orders placed at prior close (only if signal within dev)
        if orders:
            slots = 10 - len(held)
            cands = [o for o in orders if o["sym"] not in held]
            cands.sort(key=lambda o: -o["rank"])
            for o in cands[:max(slots, 0)]:
                orders_log["orders"] += 1
                t = o["sym"]; a = A[t]; j = a["row"].get(g)
                if j is None:
                    continue
                if variant.get("entry", "limit") == "open":
                    fill = a["o"][j]
                else:
                    L = o["L"]
                    if not (a["l"][j] <= L * 0.999):
                        continue
                    fill = a["o"][j] if a["o"][j] < L else L
                orders_log["filled"] += 1
                held[t] = dict(sym=t, sig_g=g - 1, entry_g=g, entry=fill, atr=o["atr"], L=o.get("L"))
        orders = []
        # 3. close: exit signals
        for t, p in held.items():
            a = A[t]; j = a["row"].get(g)
            if j is not None and a["rsi"][j] > 70 and g >= p["entry_g"]:
                pending_exit.add(t)
        # 4. close: new signals (signal day within dev window)
        if g <= end:
            spy_ok = (not variant.get("spy_filter", True)) or (spy_rsi.iloc[g] < 50)
            if spy_ok:
                for t in memb[g]:
                    a = A.get(t)
                    if a is None or t in held:
                        continue
                    j = a["row"].get(g)
                    if j is None or j < 200:
                        continue
                    c = a["c"][j]
                    if not (c > a["sma200"][j] and a["sma200"][j] > a["sma200"][j-1] and a["sma50"][j] > a["sma100"][j]):
                        continue
                    if not (a["rsi"][j] < 50):
                        continue
                    if np.isnan(a["band"][j]) or np.isnan(a["atr"][j]) or np.isnan(a["ret200"][j]):
                        continue
                    orders.append(dict(sym=t, L=a["band"][j], atr=a["atr"][j], rank=a["ret200"][j]))
    # end of data: close remaining at last close
    for t, p in held.items():
        a = A[t]
        p["exit"] = a["c"][-1]; p["exit_g"] = a["last"]; p["why"] = "end"
        trades.append(p)
    df = pd.DataFrame(trades)
    if len(df):
        df["sig_date"] = [dates[i] for i in df.sig_g]
        df["entry_date"] = [dates[i] for i in df.entry_g]
        df["exit_date"] = [dates[i] for i in df.exit_g]
    return df, orders_log


def add_metrics(df):
    gross = df.exit / df.entry - 1
    df["gross_pct"] = gross * 100
    risk = 2 * df.atr / df.entry
    for c in COSTS:
        net = df.exit * (1 - c) / (df.entry * (1 + c)) - 1
        df[f"net_{c}"] = net
        df[f"R_{c}"] = net / risk
    return df


def screen():
    cal, spy, spy_rsi, P, syms = build_panel()
    member_of = membership_lookup()
    out = {"universe_members_2003_2015": len(syms), "with_dev_data": len(P)}
    variants = {
        "P0": dict(entry="limit", sd=2.5, spy_filter=True),
        "P1": dict(entry="open", sd=2.5, spy_filter=True),
        "P2": dict(entry="limit", sd=2.0, spy_filter=True),
        "P3": dict(entry="limit", sd=2.5, spy_filter=False),
    }
    os.makedirs(os.path.join(HERE, "scratch"), exist_ok=True)
    for v, cfg in variants.items():
        df, ol = simulate(cal, spy_rsi, P, cfg, member_of)
        res = {"orders_selected": ol["orders"], "filled": ol["filled"]}
        if len(df):
            df = add_metrics(df)
            df.to_csv(os.path.join(HERE, "scratch", f"trades_dev_{v}.csv"), index=False)
            res.update(trades=len(df), symbols=int(df.sym.nunique()),
                       exit_reasons=df.why.value_counts().to_dict(),
                       win_rate_0_10=float((df["net_0.001"] > 0).mean()),
                       median_R_0_10=float(df["R_0.001"].median()),
                       avg_hold_sessions=float((df.exit_g - df.entry_g).mean()))
            for c in COSTS:
                res[f"mean_R_{c}"] = float(df[f"R_{c}"].mean())
                res[f"mean_net_pct_{c}"] = float(df[f"net_{c}"].mean() * 100)
            by = df.groupby(df.sig_date.str[:4])["R_0.001"].agg(["count", "mean"])
            res["by_year_R_0_10"] = {k: [int(r["count"]), round(float(r["mean"]), 4)] for k, r in by.iterrows()}
        out[v] = res
        print(v, json.dumps(res), flush=True)
    json.dump(out, open(os.path.join(HERE, "screen_dev.json"), "w"), indent=1, default=str)




# ---------------- statistics ----------------
SEED = 20261218


def cluster_boot_mean(vals, days, B=10000, seed=SEED):
    vals = np.asarray(vals, float)
    ud, inv = np.unique(np.asarray(days), return_inverse=True)
    s = np.bincount(inv, weights=vals, minlength=len(ud)); n = np.bincount(inv, minlength=len(ud)).astype(float)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        k = rng.integers(0, len(ud), len(ud))
        out[b] = s[k].sum() / n[k].sum()
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5)), float(np.var(out, ddof=1))


def cluster_boot_diff(v1, d1, v2, d2, B=10000, seed=SEED):
    """Day-clustered bootstrap of mean(v1) - mean(v2); days resampled from the union of signal days."""
    ud = np.unique(np.r_[np.asarray(d1), np.asarray(d2)])
    i1 = np.searchsorted(ud, np.asarray(d1)); i2 = np.searchsorted(ud, np.asarray(d2))
    s1 = np.bincount(i1, weights=np.asarray(v1, float), minlength=len(ud)); n1 = np.bincount(i1, minlength=len(ud)).astype(float)
    s2 = np.bincount(i2, weights=np.asarray(v2, float), minlength=len(ud)); n2 = np.bincount(i2, minlength=len(ud)).astype(float)
    rng = np.random.default_rng(seed)
    out = []
    for b in range(B):
        k = rng.integers(0, len(ud), len(ud))
        if n1[k].sum() == 0 or n2[k].sum() == 0:
            continue
        out.append(s1[k].sum() / n1[k].sum() - s2[k].sum() / n2[k].sum())
    return float(np.mean(v1) - np.mean(v2)), float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def trimmed_mean(x, p=0.05):
    x = np.sort(np.asarray(x, float)); k = int(len(x) * p)
    return float(x[k:len(x) - k].mean()) if len(x) - 2 * k > 0 else float("nan")


def summarize(df, spy):
    r = {}
    if not len(df):
        return dict(trades=0)
    r["trades"] = int(len(df)); r["symbols"] = int(df.sym.nunique())
    for c in COSTS:
        r[f"mean_R_{c}"] = float(df[f"R_{c}"].mean())
        r[f"mean_net_pct_{c}"] = float(df[f"net_{c}"].mean() * 100)
    lo, hi, bv = cluster_boot_mean(df["R_0.001"], df.sig_date)
    r["ci95_R_0_10"] = [lo, hi]
    lo2, hi2, _ = cluster_boot_mean(df["net_0.001"], df.sig_date)
    r["ci95_net_pct_0_10"] = [lo2 * 100, hi2 * 100]
    r["median_R_0_10"] = float(df["R_0.001"].median())
    r["trimmed5_R_0_10"] = trimmed_mean(df["R_0.001"])
    r["trimmed5_net_pct_0_10"] = trimmed_mean(df["net_0.001"]) * 100
    r["win_rate_0_10"] = float((df["net_0.001"] > 0).mean())
    r["exit_reasons"] = df.why.value_counts().to_dict()
    r["avg_hold_sessions"] = float((df.exit_g - df.entry_g).mean())
    q = df.groupby(pd.PeriodIndex(pd.to_datetime(df.sig_date), freq="Q"))["R_0.001"].agg(["count", "mean"])
    r["quarters_with_trades"] = int(len(q)); r["quarters_positive"] = int((q["mean"] > 0).sum())
    r["quarters"] = {str(k): [int(v["count"]), round(float(v["mean"]), 4)] for k, v in q.iterrows()}
    # excess over SPY over the same holding window (entry open -> exit price), net of costs
    sp_o = spy.o; sp_c = spy.c
    ex = []
    for e_d, x_d, net, why in zip(df.entry_date, df.exit_date, df["net_0.001"], df.why):
        s_in = sp_o.get(pd.Timestamp(e_d), np.nan)
        s_out = sp_o.get(pd.Timestamp(x_d), np.nan) if why == "rsi" else sp_c.get(pd.Timestamp(x_d), np.nan)
        ex.append(net - (s_out / s_in - 1))
    df = df.assign(excess_spy=ex)
    for lab, a, b in [("half1", "2016-01-01", "2020-12-31"), ("half2", "2021-01-01", "2099-01-01"),
                      ("recent_jul25_nov26", "2025-07-01", "2026-11-30"),
                      ("post_publication_from_2026_11_24", "2026-11-24", "2099-01-01")]:
        m = (df.sig_date >= a) & (df.sig_date <= b)
        r[lab] = dict(trades=int(m.sum()), mean_R_0_10=float(df.loc[m, "R_0.001"].mean()) if m.any() else None,
                      mean_net_pct_0_10=float(df.loc[m, "net_0.001"].mean() * 100) if m.any() else None,
                      mean_excess_vs_spy_pct=float(df.loc[m, "excess_spy"].mean() * 100) if m.any() else None)
    # sample size / MDE (design effect from the day-clustered bootstrap variance vs iid variance)
    n = len(df); sd = float(df["R_0.001"].std(ddof=1))
    deff = bv / (sd ** 2 / n) if n > 1 else 1.0
    r["sd_R"] = sd; r["design_effect"] = float(deff)
    r["required_n_0.2R"] = float(((1.96 + 0.84) * sd / 0.2) ** 2 * deff)
    r["mde_R"] = float(1.96 * sd * np.sqrt(deff) / np.sqrt(n))
    return r


def portfolio(df, cal, P, cost=0.001, slots=10):
    """10 slots x 10% of equity; cash earns 0. Marked at close. Returns dict of stats on the test window."""
    dates = [str(d.date()) for d in cal]
    closes = {t: b.c.reindex(cal).ffill() for t, b in P.items()}
    cash = 1.0; pos = {}; eq = []
    by_entry = {}; by_exit = {}
    for _, tr in df.iterrows():
        by_entry.setdefault(int(tr.entry_g), []).append(tr)
        by_exit.setdefault(int(tr.exit_g), []).append(tr)
    start = bisect.bisect_left(dates, TEST[0])
    exposure = []
    for g in range(start, len(cal)):
        for tr in by_exit.get(g, []):
            if tr.sym in pos and pos[tr.sym][2] == int(tr.entry_g):
                sh, _, _ = pos.pop(tr.sym)
                cash += sh * tr.exit * (1 - cost)
        for tr in by_entry.get(g, []):
            equity_now = cash + sum(sh * closes[s].iloc[g - 1] for s, (sh, _, _) in pos.items())
            alloc = min(0.10 * equity_now, cash)
            if alloc <= 0:
                continue
            sh = alloc / (tr.entry * (1 + cost))
            cash -= alloc
            pos[tr.sym] = (sh, tr.entry, int(tr.entry_g))
            if tr.exit_g == g:  # cannot happen (exit after entry) but guard
                pass
        val = cash + sum(sh * (closes[s].iloc[g] if not np.isnan(closes[s].iloc[g]) else e) for s, (sh, e, _) in pos.items())
        eq.append(val); exposure.append(1 - cash / val if val > 0 else 0)
    eqs = pd.Series(eq, index=cal[start:])
    return eqs, pd.Series(exposure, index=cal[start:])


def perf(eqs):
    yrs = (eqs.index[-1] - eqs.index[0]).days / 365.25
    ret = eqs.pct_change().dropna()
    return dict(cagr=float((eqs.iloc[-1] / eqs.iloc[0]) ** (1 / yrs) - 1),
                max_drawdown=float((eqs / eqs.cummax() - 1).min()),
                sharpe=float(ret.mean() / ret.std() * np.sqrt(252)) if ret.std() > 0 else None,
                total_return=float(eqs.iloc[-1] / eqs.iloc[0] - 1))


def prep_arrays(cal, P, sd_mult=2.5):
    pos_of = {d: i for i, d in enumerate(cal)}
    A = {}
    for t, b in P.items():
        I = indicators(b, sd_mult)
        ix = np.array([pos_of[d] for d in b.index])
        A[t] = dict(ix=ix, first=ix[0], last=ix[-1], o=b.o.values, h=b.h.values, l=b.l.values, c=b.c.values,
                    sma5=b.c.rolling(5).mean().values, sma200=I["sma"][200].values, rsi=I["rsi"].values,
                    atr=I["atr"].values, row={g: j for j, g in enumerate(ix)})
    return A


def rsi2_control(cal, P, member_of):
    """PR #258 V1 spec on this universe: close > SMA200 and RSI(2) < 10 at close t; buy open t+1; stop entry - 1.5 ATR14;
    exit next open after close > SMA5; time exit at open of entry session + 10; stop checked from entry session
    (entry session: low <= stop -> stop; later: open <= stop -> open, else low <= stop -> stop). One position per symbol."""
    A = prep_arrays(cal, P)
    dates = [str(d.date()) for d in cal]
    start = bisect.bisect_left(dates, TEST[0]); end = bisect.bisect_right(dates, TEST[1]) - 1
    trades = []
    for t, a in A.items():
        g = start
        N = len(cal)
        while g <= end:
            j = a["row"].get(g)
            if j is None or j < 200 or t not in member_of(dates[g]):
                g += 1; continue
            if not (a["c"][j] > a["sma200"][j] and a["rsi"][j] < 10) or np.isnan(a["atr"][j]):
                g += 1; continue
            # entry at open g+1
            ge = g + 1
            je = a["row"].get(ge)
            if je is None:
                g += 1; continue
            entry = a["o"][je]; atr = a["atr"][j]; stop = entry - 1.5 * atr
            if entry <= stop:
                g += 1; continue
            # walk forward
            k = ge; exit_px = None
            while True:
                jk = a["row"].get(k)
                if jk is None:
                    if k > a["last"]:
                        exit_px = a["c"][-1]; xg = a["last"]; why = "delist"; break
                    k += 1; continue
                if k == ge:
                    if a["l"][jk] <= stop:
                        exit_px = stop; xg = k; why = "stop"; break
                else:
                    if a["o"][jk] <= stop:
                        exit_px = a["o"][jk]; xg = k; why = "stop_gap"; break
                    if a["l"][jk] <= stop:
                        exit_px = stop; xg = k; why = "stop"; break
                # scheduled open exits: time exit at open of entry+10
                if k == ge + 10:
                    exit_px = a["o"][jk]; xg = k; why = "time"; break
                # signal exit at close k -> open k+1 (checked before time exit if earlier)
                if a["c"][jk] > a["sma5"][jk]:
                    kn = k + 1; jn = a["row"].get(kn)
                    while jn is None and kn <= a["last"]:
                        kn += 1; jn = a["row"].get(kn)
                    if jn is None:
                        exit_px = a["c"][-1]; xg = a["last"]; why = "delist"; break
                    if kn == ge + 10:
                        exit_px = a["o"][jn]; xg = kn; why = "time"; break
                    exit_px = a["o"][jn]; xg = kn; why = "sma5"; break
                k += 1
                if k >= N:
                    exit_px = a["c"][-1]; xg = a["last"]; why = "end"; break
            risk = 1.5 * atr / entry
            row = dict(sym=t, sig_g=g, entry_g=ge, exit_g=xg, entry=entry, exit=exit_px, why=why,
                       sig_date=dates[g], entry_date=dates[ge], exit_date=dates[xg])
            for c in COSTS:
                net = exit_px * (1 - c) / (entry * (1 + c)) - 1
                row[f"net_{c}"] = net; row[f"R_{c}"] = net / risk
            trades.append(row)
            g = max(xg, g + 1)  # one position per symbol; new signal allowed on/after exit day close
    return pd.DataFrame(trades)


def random_control(cal, P, member_of, draws=1000, seed=SEED):
    """Any eligible day: PIT members with >= 200 sessions of history; random ranking instead of 200-day return;
    entry at next open; same RSI(2) > 70 exit, same 10 slots. Returns per-draw mean R and net at 0.10%/side."""
    A = prep_arrays(cal, P)
    dates = [str(d.date()) for d in cal]
    start = bisect.bisect_left(dates, TEST[0]); end = bisect.bisect_right(dates, TEST[1]) - 1
    memb = {i: member_of(dates[i]) for i in range(start - 1, len(cal))}
    elig = {}
    for g in range(start - 1, end + 1):
        lst = []
        for t in memb[g]:
            a = A.get(t)
            if a is None:
                continue
            j = a["row"].get(g)
            if j is None or j < 200 or np.isnan(a["atr"][j]):
                continue
            lst.append(t)
        elig[g] = np.array(lst)
    res = []
    for dr in range(draws):
        rng = np.random.default_rng(seed + dr)
        held = {}; pending = set(); Rs = []; nets = []
        orders = []

        def close_pos(p, px, c=0.001):
            net = px * (1 - c) / (p["entry"] * (1 + c)) - 1
            nets.append(net); Rs.append(net / (2 * p["atr"] / p["entry"]))
        for g in range(start, len(cal)):
            for t in list(pending):
                p = held.get(t)
                if p is None:
                    pending.discard(t); continue
                a = A[t]; j = a["row"].get(g)
                if j is None:
                    if g > a["last"]:
                        close_pos(p, a["c"][-1]); del held[t]; pending.discard(t)
                    continue
                close_pos(p, a["o"][j]); del held[t]; pending.discard(t)
            for t in list(held):
                a = A[t]
                if g > a["last"]:
                    close_pos(held.pop(t), a["c"][-1]); pending.discard(t)
            if orders:
                slots = 10 - len(held)
                for t in orders[:max(slots, 0)]:
                    if t in held:
                        continue
                    a = A[t]; j = a["row"].get(g)
                    if j is None:
                        continue
                    held[t] = dict(entry=a["o"][j], atr=a["atr_sig"], entry_g=g)
            orders = []
            for t, p in held.items():
                a = A[t]; j = a["row"].get(g)
                if j is not None and a["rsi"][j] > 70 and g >= p["entry_g"]:
                    pending.add(t)
            if g <= end:
                lst = [t for t in elig[g] if t not in held]
                if lst:
                    pick = rng.permutation(len(lst))
                    orders = []
                    for kk in pick:
                        t = lst[kk]; a = A[t]; j = a["row"][g]
                        a["atr_sig"] = a["atr"][j]
                        orders.append(t)
        for t, p in held.items():
            close_pos(p, A[t]["c"][-1])
        res.append((len(Rs), float(np.mean(Rs)), float(np.mean(nets))))
        if dr % 100 == 0:
            print("random draw", dr, res[-1], flush=True)
    return res


VARIANTS = {
    "P0": dict(entry="limit", sd=2.5, spy_filter=True),
    "P1": dict(entry="open", sd=2.5, spy_filter=True),
    "P2": dict(entry="limit", sd=2.0, spy_filter=True),
    "P3": dict(entry="limit", sd=2.5, spy_filter=False),
}


def test():
    cal, spy, spy_rsi, P, syms, notes = build_panel_test()
    member_of = membership_lookup()
    out = {"universe_members": len(syms), "with_data": len(P), "notes": notes}
    os.makedirs(os.path.join(HERE, "scratch"), exist_ok=True)
    TR = {}
    for v, cfg in VARIANTS.items():
        df, ol = simulate(cal, spy_rsi, P, cfg, member_of, window=TEST)
        df = add_metrics(df)
        df.to_csv(os.path.join(HERE, "scratch", f"trades_test_{v}.csv"), index=False)
        TR[v] = df
        s = summarize(df, spy)
        s["orders_selected"] = ol["orders"]; s["filled"] = ol["filled"]
        # walk-forward: calendar years of the test window
        s["by_year_R_0_10"] = {k: [int(x["count"]), round(float(x["mean"]), 4)] for k, x in
                             df.groupby(df.sig_date.str[:4])["R_0.001"].agg(["count", "mean"]).iterrows()}
        out[v] = s
        print(v, json.dumps({k: s[k] for k in s if k != "quarters"}, default=str), flush=True)
    # neighbors (+/- 1 step): P2 = 2.0 SD (declared). 3.0 SD was not pre-registered, so not run.
    rc = rsi2_control(cal, P, member_of)
    rc.to_csv(os.path.join(HERE, "scratch", "trades_test_rsi2_control.csv"), index=False)
    out["rsi2_control"] = dict(trades=int(len(rc)), mean_R_0_10=float(rc["R_0.001"].mean()),
                              mean_R_0_05=float(rc["R_0.0005"].mean()),
                              mean_net_pct_0_10=float(rc["net_0.001"].mean() * 100),
                              exit_reasons=rc.why.value_counts().to_dict())
    d, lo, hi = cluster_boot_diff(TR["P0"]["R_0.001"], TR["P0"].sig_date, rc["R_0.001"], rc.sig_date)
    out["increment_vs_rsi2_R"] = dict(diff=d, ci95=[lo, hi])
    d, lo, hi = cluster_boot_diff(TR["P0"]["net_0.001"], TR["P0"].sig_date, rc["net_0.001"], rc.sig_date)
    out["increment_vs_rsi2_net"] = dict(diff_pct=d * 100, ci95_pct=[lo * 100, hi * 100])
    print("rsi2", json.dumps(out["rsi2_control"]), json.dumps(out["increment_vs_rsi2_R"]), flush=True)
    rnd = random_control(cal, P, member_of)
    rr = np.array([x[1] for x in rnd]); rn = np.array([x[2] for x in rnd])
    p0r = out["P0"]["mean_R_0.001"]; p0n = out["P0"]["mean_net_pct_0.001"] / 100
    out["random_control"] = dict(draws=len(rnd), mean_trades=float(np.mean([x[0] for x in rnd])),
                                mean_R_0_10=float(rr.mean()), pct95_R=float(np.percentile(rr, 95)),
                                mean_net_pct_0_10=float(rn.mean() * 100),
                                p_R=float((1 + (rr >= p0r).sum()) / (1 + len(rr))),
                                p_net=float((1 + (rn >= p0n).sum()) / (1 + len(rn))))
    print("random", json.dumps(out["random_control"]), flush=True)
    # portfolio
    try:
        eqs, expo = portfolio(TR["P0"], cal, P)
        out["portfolio_P0"] = perf(eqs); out["portfolio_P0"]["avg_exposure"] = float(expo.mean())
        spc = spy.c.reindex(eqs.index)
        out["spy_buy_hold"] = perf(spc / spc.iloc[0])
        for lab, a, b in [("half1", "2016-01-01", "2020-12-31"), ("half2", "2021-01-01", "2099-01-01")]:
            e = eqs[(eqs.index >= a) & (eqs.index <= b)]; s_ = spc[(spc.index >= a) & (spc.index <= b)]
            out["portfolio_P0"][lab] = perf(e); out["spy_buy_hold"][lab] = perf(s_ / s_.iloc[0])
        eqs.to_csv(os.path.join(HERE, "scratch", "equity_test_P0.csv"))
    except Exception as e:
        out["portfolio_error"] = repr(e)
    json.dump(out, open(os.path.join(HERE, "results_test.json"), "w"), indent=1, default=str)
    print("done", flush=True)


if __name__ == "__main__":
    {"assemble-dev": assemble_dev, "fetch-dev": fetch_dev, "screen": screen,
     "fetch-test": alpaca_fetch_test, "test": test}[sys.argv[1]]()
