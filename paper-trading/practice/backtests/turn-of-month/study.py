#!/usr/bin/env python3
"""SPY turn-of-the-month (TOM) study - DEV SCREEN ONLY (PAPER ONLY, simulated money, read-only data).
Implements paper-trading/prereg-turn-of-month-2026-12-18.md (Stock Trader, 2026-12-18) for the development
screen, plus Strategy Tester's standard post-publication screen.

Usage (data cache in $TOM_DATA, default /workspace/tom/data, outside the repo and git-ignored):
  python3 study.py fetch    # Yahoo v8 chart daily SPY, QQQ, IWM, ^IRX, period2 = 2016-01-01 (nothing from 2016+ is downloaded)
  python3 study.py screen   # dev screen on exits 2006-01-01..2015-12-31; writes results/*
The test window (2016+) is never loaded: every series is cut at 2015-12-31 on load.

Sources
  prices 1993-2015 : Yahoo Finance v8 chart API adjclose (split- and dividend-adjusted); adjusted closes stand in for MOC fills
  2016+ prices     : Alpaca SIP daily (NOT used: the screen stopped before the test window)
  T-bills          : Yahoo ^IRX (13-week T-bill yield); FRED DTB3 unreachable from this box. Only affects the
                     secondary portfolio comparison, not per-window trade returns.
"""
import os, sys, json, time, urllib.request, urllib.parse
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("TOM_DATA", "/workspace/tom/data")
OUT = os.path.join(HERE, "results")
CUT = pd.Timestamp("2015-12-31")          # last dev day; nothing later is loaded
DEV_START = pd.Timestamp("2006-01-01")    # post-publication dev screen: exits from 2006-01-01
PRE_END = pd.Timestamp("2005-12-31")
COST = {"0.05pct": 0.0005, "0.10pct": 0.0010}   # per side; verdict cost floor = 0.10%/side (brief section 3, 7)
SEED = 20261218
NDRAW = 1000
NBOOT = 10000


def fetch():
    os.makedirs(os.path.join(DATA, "yahoo"), exist_ok=True)
    for s in ["SPY", "QQQ", "IWM", "^IRX"]:
        f = os.path.join(DATA, "yahoo", s.replace("^", "") + ".json")
        if os.path.exists(f) and os.path.getsize(f) > 1000:
            continue
        u = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(s)}?period1=0&period2=1451606400"
             "&interval=1d&events=div%2Csplit")
        for a in range(5):
            try:
                b = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
                open(f, "wb").write(b)
                break
            except Exception:
                time.sleep(5 * (a + 1))
        time.sleep(0.4)
    print("fetch done")


def load(sym):
    d = json.load(open(os.path.join(DATA, "yahoo", sym + ".json")))["chart"]["result"][0]
    idx = pd.to_datetime(d["timestamp"], unit="s", utc=True).tz_convert("America/New_York").normalize().tz_localize(None)
    q = d["indicators"]["quote"][0]
    adj = d["indicators"].get("adjclose", [{}])[0].get("adjclose", q["close"])
    s = pd.Series(adj, index=idx, dtype=float)
    s = s[~s.index.duplicated(keep="last")].dropna()
    return s[s.index <= CUT]


def net(gross, c):
    """round-trip cost: buy at px*(1+c), sell at px*(1-c)."""
    return (1 + gross) * (1 - c) / (1 + c) - 1


def month_days(idx):
    """map (year, month) -> list of positions of that month's trading days."""
    m = {}
    for i, t in enumerate(idx):
        m.setdefault((t.year, t.month), []).append(i)
    return m


def nxt(ym):
    y, m = ym
    return (y + 1, 1) if m == 12 else (y, m + 1)


def tom_windows(idx, entry_off=-2, exit_k=3):
    """P0: entry = close of day -2 (2nd-to-last trading day of month M), exit = close of day +exit_k of month M+1.
    Returns list of (entry_pos, exit_pos, exit_date)."""
    md = month_days(idx)
    out = []
    for ym in sorted(md):
        nm = nxt(ym)
        if nm not in md or len(md[ym]) < 2 or len(md[nm]) < exit_k:
            continue
        e = md[ym][entry_off]
        x = md[nm][exit_k - 1]
        # skip if the next month is incomplete at the end of data (needs a following month to confirm month end)
        if nm == max(md) and idx[-1] < pd.Timestamp(nm[0], nm[1], 1) + pd.offsets.MonthEnd(0):
            continue  # next month not fully observed
        out.append((e, x, idx[x]))
    return out


def santa_windows(idx):
    """P1: entry = close before the last 5 December sessions, exit = close of January day +2."""
    md = month_days(idx)
    out = []
    for (y, m) in sorted(md):
        if m != 12 or (y + 1, 1) not in md or (y + 1, 2) not in md:
            continue
        dec = md[(y, m)]
        if len(dec) < 6:
            continue
        e = dec[-6]
        x = md[(y + 1, 1)][1]
        out.append((e, x, idx[x]))
    return out


def merged_windows(idx):
    """P2: December = Santa entry through January day +3; other months P0."""
    base = tom_windows(idx)
    santa = {x[2].year - 1: x for x in santa_windows(idx)}   # keyed by December year
    md = month_days(idx)
    out = []
    for e, x, xd in base:
        # window for month M -> M+1; the December one has entry in December
        if idx[e].month == 12 and idx[e].year in santa:
            se = santa[idx[e].year]
            jan3 = md[(idx[e].year + 1, 1)][2]
            out.append((se[0], jan3, idx[jan3]))
        else:
            out.append((e, x, xd))
    return out


def trades(px, wins, lo, hi):
    rows = []
    for e, x, xd in wins:
        if lo <= xd <= hi:
            rows.append({"entry_date": px.index[e].date(), "exit_date": xd.date(), "e": e, "x": x,
                         "gross": px.iloc[x] / px.iloc[e] - 1})
    return pd.DataFrame(rows)


def boot_ci(vals, rng, n=NBOOT):
    vals = np.asarray(vals)
    if len(vals) == 0:
        return (np.nan, np.nan)
    bs = vals[rng.integers(0, len(vals), size=(n, len(vals)))].mean(axis=1)
    return (float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)))


def summarize(df, R, rng):
    r = {"n": int(len(df))}
    if len(df) == 0:
        return r
    g = df["gross"].values
    r["gross_mean_pct"] = 100 * g.mean()
    for k, c in COST.items():
        v = net(g, c)
        lo, hi = boot_ci(v, rng)
        r[f"net_mean_pct_{k}"] = 100 * v.mean()
        r[f"net_mean_R_{k}"] = v.mean() / R
        r[f"ci95_pct_{k}"] = [100 * lo, 100 * hi]
        r[f"ci95_R_{k}"] = [lo / R, hi / R]
        r[f"median_net_pct_{k}"] = 100 * np.median(v)
        r[f"win_rate_{k}"] = float((v > 0).mean())
        q = pd.Series(v, index=pd.to_datetime(df["exit_date"])).groupby(pd.Grouper(freq="QE")).mean()
        r[f"quarters_positive_{k}"] = f"{int((q > 0).sum())}/{len(q)}"
    return r


def random_control(px, df, c, rng, draws=NDRAW):
    """one random 4-session window per P0 window, entry drawn from the same calendar month as the P0 entry,
    same fills and costs. p = share of draws with mean >= P0 mean."""
    idx = px.index
    months = pd.to_datetime(df["entry_date"]).dt.to_period("M")
    pool = {}
    for mth in months.unique():
        pos = np.where(idx.to_period("M") == mth)[0]
        pos = pos[pos + 4 < len(idx)]
        pos = pos[idx[np.minimum(pos + 4, len(idx) - 1)] <= CUT]
        pool[mth] = pos
    p0 = net(df["gross"].values, c).mean()
    means = []
    for _ in range(draws):
        v = []
        for mth in months:
            e = rng.choice(pool[mth])
            v.append(net(px.iloc[e + 4] / px.iloc[e] - 1, c))
        means.append(np.mean(v))
    means = np.array(means)
    return {"draws": draws, "control_mean_of_draw_means_pct": 100 * means.mean(),
            "control_p5_p95_pct": [100 * np.percentile(means, 5), 100 * np.percentile(means, 95)],
            "p0_mean_pct": 100 * p0, "p_value": float((means >= p0).mean())}


def ordinary_days(px, wins, lo, hi, rng):
    """mean daily SPY return on in-window sessions (-1,+1,+2,+3) vs other sessions; bootstrap by month."""
    idx = px.index
    dr = px.pct_change()
    inw = np.zeros(len(idx), bool)
    for e, x, xd in wins:
        if lo <= xd <= hi:
            inw[e + 1:x + 1] = True
    sel = (idx >= lo - pd.offsets.MonthBegin(1)) & (idx <= hi)
    d = pd.DataFrame({"r": dr.values, "in": inw}, index=idx)[sel].dropna()
    mon = d.index.to_period("M")
    groups = [g for _, g in d.groupby(mon)]
    def diff(parts):
        a = pd.concat(parts)
        return a.loc[a["in"], "r"].mean() - a.loc[~a["in"], "r"].mean()
    obs = diff(groups)
    bs = [diff([groups[i] for i in rng.integers(0, len(groups), len(groups))]) for _ in range(2000)]
    return {"in_window_daily_mean_pct": 100 * d.loc[d["in"], "r"].mean(),
            "out_window_daily_mean_pct": 100 * d.loc[~d["in"], "r"].mean(),
            "diff_pct_per_day": 100 * obs,
            "diff_ci95_pct": [100 * np.percentile(bs, 2.5), 100 * np.percentile(bs, 97.5)],
            "n_in_days": int(d["in"].sum()), "n_out_days": int((~d["in"]).sum())}


def portfolio(px, wins, lo, hi, tb, c):
    """secondary: hold SPY only inside P0 windows (costs per side), T-bills otherwise, vs SPY buy-and-hold."""
    idx = px.index
    sel = np.where((idx >= lo) & (idx <= hi))[0]
    hold = np.zeros(len(idx), bool)
    costf = np.ones(len(idx))
    for e, x, xd in wins:
        if lo <= xd <= hi and e >= sel[0]:
            hold[e + 1:x + 1] = True
            costf[e + 1] *= (1 - c)
            costf[x] *= (1 - c)
    dr = px.pct_change().fillna(0).values
    tbd = (tb.reindex(idx).ffill().fillna(0).values / 100) / 252
    eq, bh = [1.0], [1.0]
    for i in sel[1:]:
        r = (dr[i] if hold[i] else tbd[i])
        eq.append(eq[-1] * (1 + r) * costf[i])
        bh.append(bh[-1] * (1 + dr[i]))
    yrs = (idx[sel[-1]] - idx[sel[0]]).days / 365.25
    def st(v):
        v = np.array(v)
        return {"cagr_pct": 100 * (v[-1] ** (1 / yrs) - 1), "max_dd_pct": 100 * (v / np.maximum.accumulate(v) - 1).min()}
    return {"tom_plus_tbills": st(eq), "spy_buy_hold": st(bh), "exposure_share": float(hold[sel].mean())}


def halves_vs_bh(px, df, c):
    df = df.sort_values("exit_date").reset_index(drop=True)
    h = len(df) // 2
    out = []
    for part in (df.iloc[:h], df.iloc[h:]):
        a, b = pd.Timestamp(part["exit_date"].iloc[0]), pd.Timestamp(part["exit_date"].iloc[-1])
        a0 = pd.Timestamp(part["entry_date"].iloc[0])
        yrs = (b - a0).days / 365.25
        tom = np.prod(1 + net(part["gross"].values, c))
        bh = px[b] / px[a0]
        out.append({"from": str(a0.date()), "to": str(b.date()), "n": int(len(part)),
                    "tom_total_ret_pct": 100 * (tom - 1), "tom_ann_pct": 100 * (tom ** (1 / yrs) - 1),
                    "spy_bh_total_ret_pct": 100 * (bh - 1), "spy_bh_ann_pct": 100 * (bh ** (1 / yrs) - 1)})
    return out


def screen():
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(SEED)
    spy = load("SPY")
    idx = spy.index
    tb = load("IRX")
    roll4 = spy / spy.shift(4) - 1
    R_all = float(roll4.std())
    R_dev = float(roll4[(idx >= DEV_START)].std())
    R_brief = 0.02207
    res = {"study": "SPY turn of the month - dev screen", "paper_only": True,
           "sources": {"prices": "Yahoo Finance v8 chart API adjclose, downloaded with period2=2016-01-01",
                       "test_window_loaded": False,
                       "tbills": "Yahoo ^IRX (FRED DTB3 unreachable)", "alpaca_sip": "not used (screen only)"},
           "data_range": [str(idx[0].date()), str(idx[-1].date())],
           "R_definition": "SD of all rolling 4-session SPY adjclose returns",
           "R_pct": {"1993-2015": 100 * R_all, "dev_2006-2015": 100 * R_dev, "brief_post2005": 100 * R_brief},
           "costs_per_side": COST, "seed": SEED}
    R = R_dev
    p0w = tom_windows(idx)
    dev = trades(spy, p0w, DEV_START, CUT)
    pre = trades(spy, p0w, idx[0], PRE_END)
    res["counts"] = {"pre2005_exits": int(len(pre)), "dev_2006_2015_exits": int(len(dev)),
                     "first_dev_exit": str(dev["exit_date"].iloc[0]), "last_dev_exit": str(dev["exit_date"].iloc[-1])}
    res["P0_dev"] = summarize(dev, R, rng)
    res["P0_pre2005_descriptive"] = summarize(pre, R_all, rng)
    res["control_random_windows_dev_0.10pct"] = random_control(spy, dev, COST["0.10pct"], rng)
    res["control_random_windows_dev_0.05pct"] = random_control(spy, dev, COST["0.05pct"], rng)
    res["control_ordinary_days_dev"] = ordinary_days(spy, p0w, DEV_START, CUT, rng)
    res["halves_vs_bh_dev_0.10pct"] = halves_vs_bh(spy, dev, COST["0.10pct"])
    res["portfolio_dev_0.10pct_descriptive"] = portfolio(spy, p0w, DEV_START, CUT, tb, COST["0.10pct"])
    # variants (logged, none can pass)
    sant = trades(spy, santa_windows(idx), DEV_START, CUT)
    res["P1_santa_dev_descriptive_untestable"] = summarize(sant, R, rng)
    res["P2_tom_santa_dev"] = summarize(trades(spy, merged_windows(idx), DEV_START, CUT), R, rng)
    res["P3_window_m1_to_p2_dev"] = summarize(trades(spy, tom_windows(idx, exit_k=2), DEV_START, CUT), R, rng)
    for s in ("QQQ", "IWM"):
        p = load(s)
        res[f"P4_{s}_dev"] = summarize(trades(p, tom_windows(p.index), DEV_START, CUT), R, rng)
    # screen decision
    d = res["P0_dev"]
    meanR = d["net_mean_R_0.10pct"]
    ci = d["ci95_R_0.10pct"]
    ctl = res["control_random_windows_dev_0.10pct"]
    reasons = []
    if meanR <= 0.05:
        reasons.append(f"net mean {meanR:+.3f}R <= +0.05R screen floor")
    if ci[0] <= 0 <= ci[1]:
        reasons.append("net mean within its 95% CI of 0 (brief section 1 stop rule)")
    if ctl["p_value"] >= 0.05:
        reasons.append(f"not above random-window control (p={ctl['p_value']:.3f}) (brief section 1 stop rule)")
    res["screen_verdict"] = {"P0_dev_net_R_at_0.10pct": meanR, "stop": bool(reasons), "reasons": reasons,
                             "verdict": "FAIL at dev screen" if reasons else "screen passed; test window informational only"}
    json.dump(res, open(os.path.join(OUT, "screen_results.json"), "w"), indent=1, default=str)
    for nm, df in (("p0_dev", dev), ("p0_pre2005", pre)):
        df.drop(columns=["e", "x"]).to_csv(os.path.join(OUT, f"{nm}_trades.csv"), index=False)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        fetch()
    elif sys.argv[1] == "screen":
        screen()
