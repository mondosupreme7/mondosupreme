#!/usr/bin/env python3
"""Dojidad momentum swing setup (5-EMA / 10-SMA cross) on point-in-time S&P 500. PAPER-ONLY study.

One documented pipeline:
  python3 study.py screen   # dev 2005-2015 (Yahoo v8 daily, adjclose-scaled). Stops if P0 @0.10%/side <= +0.05R or < 75 trades.
  python3 study.py test     # test 2016-2026 (Alpaca SIP daily, split-adjusted). Run once, only if the screen passed.

Rules: paper-trading brief prereg-dojidad-momentum-2026-12-18.md (copied here as PREREG.md). Data caches stay outside the repo.
"""
import sys, os, json, glob, pickle, bisect, datetime
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "scratch")
HIST = "/workspace/stock-trader/dojidad-count/sp500_hist.csv"
YD = "/workspace/setupalpha/data/yahoo_dev"                    # Yahoo v8 chart JSON (SetupAlpha #268)
PKL = "/workspace/rubber-band/data/dev_chart"                   # Yahoo v8 chart pkl (rubber band study)
D7 = "/workspace/stock-trader/double7-count/split"              # Alpaca SIP daily, adjustment=split
BACKFILL = "/workspace/stock-trader/breadth-count/alpaca_missing/split.json"  # 143 removed members, Alpaca SIP split
AT = "/workspace/setupalpha/data/alpaca_test/missing_fetch_split.json"        # Alpaca SIP split, SPY + 33 members
ALIAS = {"FB": "META"}
COSTS = [0.0005, 0.0010, 0.0015]
VERDICT_COST = 0.0010
SEED = 20261218
VARIANTS = ["P0", "P1", "P2", "P3", "P4"]


def load_hist():
    h = pd.read_csv(HIST)
    return h.date.tolist(), [set(x.split(",")) for x in h.tickers]


def membership_lookup():
    dates, snaps = load_hist()
    def m(d):
        k = bisect.bisect_right(dates, d) - 1
        return snaps[max(k, 0)]
    return m


def members_between(a, b):
    dates, snaps = load_hist()
    s = set()
    k0 = max(bisect.bisect_right(dates, a) - 1, 0)
    for d, sn in zip(dates[k0:], snaps[k0:]):
        if d <= b:
            s |= sn
    return s


# ---------------- data ----------------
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


def load_dev(t):
    """Yahoo v8 daily, OHLC scaled by adjclose/close (split- and dividend-adjusted). Bars through 2016-01-29 only."""
    df = None
    f = os.path.join(YD, f"{t}.json")
    if os.path.exists(f):
        df = parse_yahoo_json(json.load(open(f)))
    if df is None:
        p = os.path.join(PKL, f"{t.replace('.', '-')}.pkl")
        if os.path.exists(p):
            b = pickle.load(open(p, "rb")).get("bars")
            if b is not None and len(b):
                df = b[["Open", "High", "Low", "Close", "Adj Close"]].astype(float)
                df = df[~df.index.duplicated(keep="last")]
    if df is None:
        return None
    df = df[df.index <= "2016-01-29"]
    df = df.dropna(subset=["Open", "High", "Low", "Close", "Adj Close"])
    df = df[(df.Close > 0) & (df["Adj Close"] > 0)]
    if len(df) == 0:
        return None
    k = df["Adj Close"] / df["Close"]
    return pd.DataFrame({"o": df.Open * k, "h": df.High * k, "l": df.Low * k, "c": df["Adj Close"]})


def alpaca_series():
    S = {}
    for f in glob.glob(os.path.join(D7, "*.json")):
        S.update(json.load(open(f)))
    for k, v in json.load(open(BACKFILL)).items():
        S.setdefault(k, v)
    for k, v in json.load(open(AT)).items():
        S.setdefault(k, v)
    for a, b in ALIAS.items():
        if a not in S and b in S:
            S[a] = S[b]
    return S


def cut_reused(t, df, cal_pos, member_of):
    """Reused tickers: split at gaps > 10 sessions, keep the segment overlapping this ticker's membership."""
    ix = [cal_pos[d] for d in df.index]
    cuts = [k for k in range(1, len(ix)) if ix[k] - ix[k - 1] > 10]
    if not cuts:
        return df, False
    bounds = [0] + cuts + [len(ix)]
    best, best_n = None, -1
    for a, b in zip(bounds[:-1], bounds[1:]):
        seg = df.iloc[a:b]
        n_mem = sum(1 for d in seg.index if t in member_of(str(d.date())))
        if n_mem > best_n:
            best, best_n = seg, n_mem
    return best, True


def build_panel(window):
    member_of = membership_lookup()
    notes = {"corrupt": [], "reused_ticker_cut": [], "no_data": []}
    P = {}
    if window == "dev":
        spy = load_dev("SPY")
        cal = spy.index
        cal_pos = {d: i for i, d in enumerate(cal)}
        syms = sorted(members_between("2003-01-01", "2015-12-31"))
        for t in syms:
            b = load_dev(t)
            if b is None:
                notes["no_data"].append(t); continue
            b = b[b.index.isin(cal)]
            if len(b) < 5:
                notes["no_data"].append(t); continue
            flat = float(((b.o == b.h) & (b.h == b.l) & (b.l == b.c)).mean())
            if flat > 0.5:
                notes["corrupt"].append((t, round(flat, 3))); continue
            b, cut = cut_reused(t, b, cal_pos, member_of)
            if cut:
                notes["reused_ticker_cut"].append(t)
            P[t] = b
    else:
        S = alpaca_series()
        rows = S["SPY"]
        cal = pd.to_datetime([x[0] for x in rows])
        spy = pd.DataFrame({"o": [x[1] for x in rows], "h": [x[2] for x in rows], "l": [x[3] for x in rows],
                            "c": [x[4] for x in rows]}, index=cal, dtype=float)
        cal_pos = {d: i for i, d in enumerate(cal)}
        syms = sorted(members_between("2015-01-01", "2026-12-31"))
        for t in syms:
            v = S.get(t)
            if not v:
                notes["no_data"].append(t); continue
            df = pd.DataFrame(v, columns=["d", "o", "h", "l", "c", "v"]).drop_duplicates("d")
            df.index = pd.to_datetime(df.d)
            df = df[["o", "h", "l", "c"]].astype(float)
            df = df[(df.c > 0) & df.index.isin(cal)]
            if len(df) < 5:
                notes["no_data"].append(t); continue
            df, cut = cut_reused(t, df, cal_pos, member_of)
            if cut:
                notes["reused_ticker_cut"].append(t)
            P[t] = df
    return cal, spy, P, syms, notes, member_of


# ---------------- simulation ----------------
def prep(df, cal):
    """Align a symbol to the SPY calendar; missing sessions inside the series stay NaN (no bar = no trading that day)."""
    s = df.reindex(cal[(cal >= df.index[0]) & (cal <= df.index[-1])])
    c = s.c.to_numpy(float)
    # indicators on the symbol's own observed bars (forward-filled closes would distort MAs); compute on non-NaN rows
    obs = ~np.isnan(c)
    cs = pd.Series(c[obs])
    ema = cs.ewm(span=5, adjust=False).mean().to_numpy()
    m10 = cs.rolling(10).mean().to_numpy(); m21 = cs.rolling(21).mean().to_numpy()
    m50 = cs.rolling(50).mean().to_numpy(); m200 = cs.rolling(200).mean().to_numpy()
    n = len(cs)
    up = np.zeros(n, bool); dn = np.zeros(n, bool)
    up[1:] = (ema[1:] > m10[1:]) & (ema[:-1] <= m10[:-1])
    dn[1:] = (ema[1:] < m10[1:]) & (ema[:-1] >= m10[:-1])
    idx_obs = np.flatnonzero(obs)
    full = lambda a: _scatter(a, idx_obs, len(c), np.nan)
    return dict(dates=s.index, o=s.o.to_numpy(float), h=s.h.to_numpy(float), l=s.l.to_numpy(float), c=c,
                ema=full(ema), m10=full(m10), m21=full(m21), m50=full(m50), m200=full(m200),
                up=full(up.astype(float)), dn=full(dn.astype(float)), nobs_before=np.cumsum(obs) - obs,
                obs=obs)


def _scatter(a, idx, n, fill):
    out = np.full(n, fill, float)
    out[idx] = a
    return out


def simulate(sym, A, variant, member_of, cal_str):
    o, l, c, ema = A["o"], A["l"], A["c"], A["ema"]
    n = len(c)
    sig = (A["up"] == 1) & (c > A["m21"])
    if variant in ("P1", "P4"):
        sig &= c > A["m50"]
    if variant in ("P2", "P4"):
        sig &= c > A["m200"]
    trades = []
    i = 0
    while i < n - 1:
        if not sig[i] or A["nobs_before"][i] < 200:
            i += 1; continue
        d = cal_str[i]
        if sym not in member_of(d):
            i += 1; continue
        e = i + 1
        # entry at next open; if the next session has no bar, use the next available bar
        while e < n and np.isnan(o[e]):
            e += 1
        if e >= n:
            break
        if variant == "P3" and not (o[e] > c[i]):
            i += 1; continue
        stop = ema[i] * 0.995
        if o[e] <= stop:
            i += 1; continue
        entry = o[e]
        j = e; xp = None; reason = None; xj = None
        while j < n:
            if np.isnan(c[j]):
                j += 1; continue
            if j > e and o[j] <= stop:
                xp, reason, xj = o[j], "stop_gap", j; break
            if l[j] <= stop:
                xp, reason, xj = stop, "stop", j; break
            if A["dn"][j] == 1:
                k = j + 1
                while k < n and np.isnan(o[k]):
                    k += 1
                if k < n:
                    if o[k] <= stop:   # stop and cross exit land on the same open: stop fill
                        xp, reason, xj = o[k], "stop_gap", k
                    else:
                        xp, reason, xj = o[k], "cross", k
                else:
                    xp, reason, xj = c[j], "open_end", j
                break
            j += 1
        if xp is None:
            last = np.flatnonzero(~np.isnan(c))[-1]
            xp, reason, xj = c[last], "delisted_or_end", last
        risk = entry - stop
        trades.append(dict(sym=sym, sig=d, entry_d=cal_str[e], exit_d=cal_str[xj], entry=entry, exit=xp,
                           stop=stop, risk=risk, reason=reason, hold=xj - e + 1))
        # position occupies through the exit; a new signal is possible at the close of the exit day
        i = max(xj, i + 1)
        if reason in ("stop", "stop_gap") and xj == e:
            i = e  # stopped on entry day intraday/at open: close of entry day may signal
    return trades


def net_r(T, cost):
    return (T.exit * (1 - cost) - T.entry * (1 + cost)) / T.risk


def run_variants(cal, P, member_of):
    A = {s: prep(df, cal) for s, df in P.items()}
    out = {}
    for v in VARIANTS:
        rows = []
        for s in P:
            rows += simulate(s, A[s], v, member_of, [str(d.date()) for d in A[s]["dates"]])
        T = pd.DataFrame(rows)
        for cst in COSTS:
            T[f"r_{cst:.4f}"] = net_r(T, cst)
        out[v] = T
    return out, A


# ---------------- stats ----------------
def cluster_boot_mean(vals, days, B=10000, seed=SEED):
    vals = np.asarray(vals, float)
    g = pd.DataFrame({"v": vals, "d": days}).groupby("d").v.agg(["sum", "count"])
    s, n = g["sum"].to_numpy(), g["count"].to_numpy()
    rng = np.random.default_rng(seed)
    k = len(s)
    means = np.empty(B)
    for b in range(B):
        ix = rng.integers(0, k, k)
        means[b] = s[ix].sum() / n[ix].sum()
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)), means


def design_effect(vals, days):
    df = pd.DataFrame({"v": np.asarray(vals, float), "d": days})
    n = len(df)
    if n < 3:
        return 1.0
    grand = df.v.mean()
    g = df.groupby("d").v.agg(["mean", "count"])
    k = len(g)
    msb = (g["count"] * (g["mean"] - grand) ** 2).sum() / max(k - 1, 1)
    msw = ((df.v - df.groupby("d").v.transform("mean")) ** 2).sum() / max(n - k, 1)
    n0 = (n - (g["count"] ** 2).sum() / n) / max(k - 1, 1)
    icc = (msb - msw) / (msb + (n0 - 1) * msw) if (msb + (n0 - 1) * msw) > 0 else 0.0
    icc = max(icc, 0.0)
    return float(1 + (n / k - 1) * icc), float(icc)


def trimmed_mean(x, p=0.05):
    x = np.sort(np.asarray(x, float)); k = int(len(x) * p)
    return float(x[k:len(x) - k].mean()) if len(x) - 2 * k > 0 else float("nan")


def coverage(cal, P, member_of, a, b):
    days = [d for d in cal if a <= str(d.date()) <= b]
    tot = cov = 0
    by_year = {}
    miss_names = {}
    for d in days:
        ds = str(d.date())
        mem = member_of(ds)
        y = ds[:4]
        by_year.setdefault(y, [0, 0])
        for t in mem:
            tot += 1; by_year[y][1] += 1
            df = P.get(t)
            ok = df is not None and df.index[0] <= d <= df.index[-1]
            if ok:
                cov += 1; by_year[y][0] += 1
            else:
                miss_names[t] = miss_names.get(t, 0) + 1
    return dict(member_days=tot, covered=cov, pct=round(100 * cov / tot, 2),
                by_year_pct={y: round(100 * v[0] / v[1], 1) for y, v in by_year.items()},
                names_missing_any=len(miss_names),
                top_missing=sorted(miss_names.items(), key=lambda x: -x[1])[:15])


def loser_bound(T, cov, cost_col, avg_loss):
    """Uncovered member-days produce trades at the covered rate; each counts as a loser."""
    if cov["covered"] == 0:
        return {}
    uncovered = cov["member_days"] - cov["covered"]
    m = len(T) * uncovered / cov["covered"]
    s = T[cost_col].sum()
    return dict(missing_trades_est=round(m, 1),
                bound_at_minus_1R=round((s - m) / (len(T) + m), 4),
                bound_at_avg_loser=round((s + m * avg_loss) / (len(T) + m), 4),
                avg_loser_R=round(avg_loss, 4))


def summarize(T, label):
    col = "r_0.0010"
    r = dict(period=label, trades=int(len(T)))
    if len(T) == 0:
        return r
    for cst in COSTS:
        r[f"mean_R_{cst*100:.2f}pct"] = round(float(T[f"r_{cst:.4f}"].mean()), 4)
    lo, hi, _ = cluster_boot_mean(T[col], T.sig)
    r["ci95_day_clustered_0.10"] = [round(lo, 4), round(hi, 4)]
    r["win_rate"] = round(float((T[col] > 0).mean()), 4)
    r["trimmed_mean_5pct"] = round(trimmed_mean(T[col]), 4)
    r["median_hold"] = float(T.hold.median())
    r["exit_reasons"] = T.reason.value_counts().to_dict()
    q = T.assign(q=pd.PeriodIndex(pd.to_datetime(T.entry_d), freq="Q").astype(str)).groupby("q")[col].mean()
    r["quarters_positive"] = f"{int((q > 0).sum())}/{len(q)}"
    return r


def in_window(T, a, b):
    return T[(T.entry_d >= a) & (T.entry_d <= b)]


def screen():
    os.makedirs(SCRATCH, exist_ok=True)
    cal, spy, P, syms, notes, member_of = build_panel("dev")
    cov = coverage(cal, P, member_of, "2005-01-01", "2015-12-31")
    res, A = run_variants(cal, P, member_of)
    out = {"window": "dev", "sources": "Yahoo v8 chart daily (SetupAlpha #268 cache data/yahoo_dev; rubber-band pkl fallback); OHLC x adjclose/close",
           "symbols_in_universe": len(syms), "symbols_with_data": len(P), "notes": notes, "coverage": cov, "variants": {}}
    for v in VARIANTS:
        T = in_window(res[v], "2005-01-01", "2015-12-31")
        T.to_csv(os.path.join(SCRATCH, f"trades_dev_{v}.csv"), index=False)
        s = summarize(T, "dev 2005-2015")
        if len(T):
            losses = T[T["r_0.0010"] < 0]["r_0.0010"]
            s["loser_bound"] = loser_bound(T, cov, "r_0.0010", float(losses.mean()) if len(losses) else -1.0)
            de, icc = design_effect(T["r_0.0010"], T.sig)
            sd = float(T["r_0.0010"].std())
            s["sd_R"] = round(sd, 4); s["day_design_effect"] = round(de, 3); s["icc"] = round(icc, 4)
            s["mde_80pct"] = round(2.8 * sd * np.sqrt(de / len(T)), 4)
        out["variants"][v] = s
    p0 = out["variants"]["P0"]
    out["screen_pass"] = bool(p0["trades"] >= 75 and p0["mean_R_0.10pct"] > 0.05)
    # survivorship bound split: names with no history in any source vs names whose history exists only from 2016 (Alpaca backfill)
    bf = {k.replace(".", "-") for k in json.load(open(BACKFILL))}
    nod = set(notes["no_data"]) | {t for t, _ in notes["corrupt"]}
    never = {t for t in nod if t.replace(".", "-") not in bf}
    md = {"never_history": 0, "history_from_2016_only": 0, "partial": 0}
    for d in cal:
        ds = str(d.date())
        if not ("2005-01-01" <= ds <= "2015-12-31"):
            continue
        for t in member_of(ds):
            df = P.get(t)
            if df is not None and df.index[0] <= d <= df.index[-1]:
                continue
            md["never_history" if t in never else "history_from_2016_only" if t in nod else "partial"] += 1
    out["uncovered_member_days_split"] = dict(md, names_never_history=len(never),
                                              names_history_from_2016_only=len(nod - never))
    T0 = pd.read_csv(os.path.join(SCRATCH, "trades_dev_P0.csv"))
    nb = {}
    for cst in COSTS:
        col = f"r_{cst:.4f}"
        al = float(T0[T0[col] < 0][col].mean())
        u = md["never_history"]; n = len(T0); m = n * u / cov["covered"]; ssum = T0[col].sum()
        nb[col] = dict(missing_trades_est=round(m, 1), bound_at_minus_1R=round((ssum - m) / (n + m), 4),
                       bound_at_avg_loser=round((ssum + m * al) / (n + m), 4))
    out["P0_loser_bound_never_history_names_only"] = nb
    rows = []
    for v in VARIANTS:
        T = pd.read_csv(os.path.join(SCRATCH, f"trades_dev_{v}.csv"))
        q = T.assign(q=pd.PeriodIndex(pd.to_datetime(T.entry_d), freq="Q").astype(str)).groupby("q")["r_0.0010"].agg(["count", "mean"])
        for qq, rr in q.iterrows():
            rows.append(dict(variant=v, quarter=qq, trades=int(rr["count"]), mean_R_0_10=round(float(rr["mean"]), 4)))
    pd.DataFrame(rows).to_csv(os.path.join(HERE, "quarters_dev.csv"), index=False)
    json.dump(out, open(os.path.join(HERE, "screen_dev.json"), "w"), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "screen":
        screen()
    else:
        print(__doc__)
