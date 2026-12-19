#!/usr/bin/env python3
"""Connors Double 7 study, long only, liquid US stocks (PAPER ONLY, simulated money, read-only data).
Implements PREREG.md in this folder (Stock Trader's pre-registration of 2026-12-18).

Usage (data cache $D7_DATA, default /workspace/double7/data, outside the repo and git-ignored):
  python3 study.py screen   # post-publication dev screen: P0/P2/P3 + P0 ex-RSI(2) overlap + coverage/bound,
                            # signals 2009-01-01..2015-12-31, dev data only
  python3 study.py test     # one test run on 2016+ (only if the screen passes)

Extra test sources
  test prices : Alpaca SIP daily bars 2016-01-04..2026-12-17, split-adjusted (signals, ATR, fills) and raw
                (price screen, dollar volume), fetched read-only by Stock Trader for this study's trade count
                (/workspace/stock-trader/double7-count/{split,raw}). SPY: Alpaca SIP daily, split and "all"
                (dividend-adjusted) adjustments, fetched by this script's author into data/alpaca_test/SPY.json.
  universe    : Stock Trader's double7-count/universe.json (same Alpaca asset build, without the 15 fixed ETFs),
                minus names whose asset name marks an ETF/ETN/fund family, SPAC, warrant, unit or preferred
                (same filter Stock Trader used for the trade-count estimate).

Sources
  universe : Alpaca asset lists (active + inactive, NYSE/NASDAQ/ARCA/AMEX/BATS), built by the rubber band
             study (#266), /workspace/rubber-band/data/universe.json. ETFs, funds, warrants, units,
             preferreds, rights and notes are excluded by name; the 15 fixed ETFs are dropped here.
  dev      : Yahoo Finance v8 chart API daily bars (split-adjusted OHLC + adjclose + split events),
             2003-01-02..2016-01-29, cache from #266 (/workspace/rubber-band/data/dev_chart). Nothing is
             downloaded again. Bars after 2015-12-31 are used only to close dev trades.
  test     : Alpaca SIP daily bars 2016-01-04.. (not used unless the screen passes).
Signals, ATR and fills use dividend-and-split-adjusted prices (OHLC scaled by adjclose/close). The $10 screen
uses the as-traded close, rebuilt from Yahoo split events (including splits after 2016). Dollar volume uses
split-adjusted close x volume, where split factors cancel.
"""
import os, sys, json, glob
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("D7_DATA", os.path.join(HERE, "data"))
SCREEN = ("2009-01-01", "2015-12-31")
COSTS = (0.0005, 0.0010, 0.0015)   # per side; verdict cost floor 0.10%/side (brief section 5)
NBOOT, NDRAW, SEED = 5000, 1000, 20261218


# ---------------------------------------------------------------- data
def universe():
    uni = json.load(open(os.path.join(DATA, "universe.json")))
    return {s: v for s, v in uni.items() if v != "etf"}


def load_dev(sym):
    f = os.path.join(DATA, "dev_chart", f"{sym}.pkl")
    if not os.path.exists(f):
        return None
    x = pd.read_pickle(f)
    df = x["bars"]
    if df is None or not len(df):
        return None
    df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
    df = df[~df.index.duplicated(keep="last")].sort_index()
    spl = pd.Series(0.0, index=df.index)
    for d, rr in x["splits"]:
        pos = df.index.searchsorted(pd.Timestamp(d))
        if pos < len(df):
            spl.iloc[pos] = (spl.iloc[pos] if spl.iloc[pos] > 0 else 1.0) * rr
    ratio = spl.where(spl > 0, 1.0).values
    after = np.ones(len(df))
    run = 1.0
    for i in range(len(df) - 1, -1, -1):
        after[i] = run
        run *= ratio[i]
    df["split_after"] = after
    df = df[df.index <= pd.Timestamp("2016-01-29")]
    return df if len(df) else None


def wilder_atr(h, l, c, n=14):
    pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    tr[0] = h[0] - l[0]
    atr = np.full(len(c), np.nan)
    if len(c) > n:
        atr[n] = np.nanmean(tr[1:n + 1])
        for i in range(n + 1, len(c)):
            atr[i] = (atr[i - 1] * (n - 1) + tr[i]) / n
    return atr


def rsi2(c):
    d = np.diff(c, prepend=np.nan)
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    out = np.full(len(c), np.nan)
    if len(c) > 3:
        au, ad = np.nanmean(up[1:3]), np.nanmean(dn[1:3])
        out[2] = 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)
        for i in range(3, len(c)):
            au = (au + up[i]) / 2
            ad = (ad + dn[i]) / 2
            out[i] = 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)
    return out


def prep(df):
    c_raw = df["Close"]
    adj = df["Adj Close"] if "Adj Close" in df else c_raw
    k = (adj / c_raw).replace([np.inf, -np.inf], np.nan).ffill().fillna(1.0)
    o, h, l, c = (df["Open"] * k).values, (df["High"] * k).values, (df["Low"] * k).values, adj.values
    astraded = c_raw.values * df["split_after"].values
    adv = (c_raw * df["Volume"]).rolling(20).mean().values
    s = pd.Series(c)
    sma200 = s.rolling(200).mean().values
    lo7 = s.rolling(7).min().values
    hi7 = s.rolling(7).max().values
    return dict(dates=df.index, o=o, h=h, l=l, c=c, sma200=sma200, lo7=lo7, hi7=hi7, atr=wilder_atr(h, l, c),
                astraded=astraded, adv=adv, rsi2=rsi2(c), n=len(df))


# ---------------------------------------------------------------- simulation
def signals(P, trend=True):
    c = P["c"]
    ok = np.isfinite(P["lo7"]) & np.isfinite(P["adv"]) & np.isfinite(P["atr"]) & (P["atr"] > 0)
    ok &= (P["astraded"] > 10) & (P["adv"] >= 1e8)
    ok &= c <= P["lo7"] + 1e-12
    if trend:
        ok &= np.isfinite(P["sma200"]) & (c > P["sma200"])
    return ok


def exit_trade(P, e, timestop=True, maxhold=60):
    """Position entered at open of session e. Returns (exit_price, exit_index, reason, exit_at_open)."""
    c, o, hi7, n = P["c"], P["o"], P["hi7"], P["n"]
    d = e
    while d < n:
        held = d - e + 1
        if np.isfinite(hi7[d]) and c[d] >= hi7[d] - 1e-12:
            if d + 1 < n:
                return o[d + 1], d + 1, "high7", True
            return c[d], d, "end_of_data", False
        if timestop and held >= maxhold:
            if d + 1 < n:
                return o[d + 1], d + 1, "time", True
            return c[d], d, "end_of_data", False
        d += 1
    return c[n - 1], n - 1, "delist_or_end", False


def simulate(sym, P, start, end, trend=True, timestop=True):
    sig = signals(P, trend)
    dates, n = P["dates"], P["n"]
    trades = []
    busy_until = -1   # last index on which the name is still held at the close
    for t in range(n - 1):
        if not sig[t]:
            continue
        sd = dates[t]
        if sd < pd.Timestamp(start) or sd > pd.Timestamp(end):
            continue
        e = t + 1
        if t <= busy_until:
            continue
        entry = P["o"][e]
        if not (np.isfinite(entry) and entry > 0):
            continue
        px, x, reason, at_open = exit_trade(P, e, timestop)
        busy_until = (x - 1) if at_open else x
        trades.append(dict(symbol=sym, signal_date=sd, entry_date=dates[e], exit_date=dates[x],
                           sig_i=t, entry_i=e, exit_i=x, entry=entry, exit=px,
                           rfrac=2.0 * P["atr"][t] / entry, hold=x - e + (0 if at_open else 1), reason=reason))
    return trades


def eligible_days(P, start, end, trend=True):
    """Control (a): days on which a random entry is allowed (liquidity screen, and close > SMA200 unless P2)."""
    ok = np.isfinite(P["adv"]) & np.isfinite(P["atr"]) & (P["atr"] > 0)
    ok &= (P["astraded"] > 10) & (P["adv"] >= 1e8)
    if trend:
        ok &= np.isfinite(P["sma200"]) & (P["c"] > P["sma200"])
    d = P["dates"]
    ok &= (d >= pd.Timestamp(start)) & (d <= pd.Timestamp(end))
    idx = np.where(ok)[0]
    return idx[idx < P["n"] - 1]


def net_r(T, cost):
    ret = T["exit"] * (1 - cost) / (T["entry"] * (1 + cost)) - 1
    return ret / T["rfrac"]


def net_pct(T, cost):
    return 100 * (T["exit"] * (1 - cost) / (T["entry"] * (1 + cost)) - 1)


def cluster_boot(T, vals, nboot=NBOOT, seed=SEED):
    """Day-clustered bootstrap of the mean: resample signal days with replacement."""
    rng = np.random.default_rng(seed)
    g = pd.DataFrame({"d": T["signal_date"].values, "v": np.asarray(vals)}).groupby("d")["v"].agg(["sum", "count"])
    S, C = g["sum"].values, g["count"].values
    k = len(S)
    if k < 2:
        return (np.nan, np.nan)
    pick = rng.integers(0, k, size=(nboot, k))
    m = S[pick].sum(1) / C[pick].sum(1)
    lo, hi = np.percentile(m, [2.5, 97.5])
    return float(lo), float(hi), float(m.std(ddof=1))


def design_effect(T, vals):
    v = np.asarray(vals)
    _, _, bs = cluster_boot(T, v)
    iid = v.std(ddof=1) / np.sqrt(len(v))
    return float((bs / iid) ** 2) if iid > 0 else np.nan


def summarize(T, label):
    out = {"label": label, "trades": int(len(T))}
    if not len(T):
        return out
    out["symbols"] = int(T.symbol.nunique())
    out["median_trades_per_entry_day"] = float(T.groupby("entry_date").size().median())
    out["avg_hold_sessions"] = round(float(T.hold.mean()), 2)
    out["exit_reasons"] = T.reason.value_counts().to_dict()
    for cst in COSTS:
        r = net_r(T, cst)
        out[f"mean_R_{cst*100:.2f}"] = round(float(r.mean()), 4)
        out[f"mean_net_pct_{cst*100:.2f}"] = round(float(net_pct(T, cst).mean()), 4)
    r = net_r(T, 0.001)
    lo, hi, _ = cluster_boot(T, r)
    out["ci95_day_clustered_R_0.10"] = [round(lo, 4), round(hi, 4)]
    out["win_rate_0.10"] = round(float((r > 0).mean()), 4)
    out["median_R_0.10"] = round(float(r.median()), 4)
    srt = np.sort(r.values)
    k = int(0.05 * len(srt))
    out["trimmed5_mean_R_0.10"] = round(float(srt[k:len(srt) - k].mean()), 4)
    out["day_design_effect"] = round(design_effect(T, r), 3)
    out["by_year_R_0.10"] = {y: [int(len(g)), round(float(net_r(g, 0.001).mean()), 4)]
                             for y, g in T.groupby(T.signal_date.dt.year)}
    return out


def rsi_overlap(P_by_sym, T):
    """P0 entries whose signal falls within +-2 sessions of an RSI(2) signal (close > SMA200, RSI(2) < 10) on the same name."""
    flags = []
    for sym, g in T.groupby("symbol"):
        P = P_by_sym[sym]
        rs = np.isfinite(P["rsi2"]) & (P["rsi2"] < 10) & np.isfinite(P["sma200"]) & (P["c"] > P["sma200"])
        for i in g.sig_i.values:
            a, b = max(0, i - 2), min(P["n"], i + 3)
            flags.append((g.index[g.sig_i.values == i][0], bool(rs[a:b].any())))
    s = pd.Series({k: v for k, v in flags})
    return s.reindex(T.index).values


# ---------------------------------------------------------------- screen
def screen():
    uni = universe()
    P_by, cover = {}, {}
    for s in sorted(uni):
        df = load_dev(s)
        if df is None:
            continue
        P_by[s] = prep(df)
        cover[s] = uni[s]
    res = {"window": "post-publication dev screen", "signals": f"{SCREEN[0]}..{SCREEN[1]}",
           "sources": {"universe": "Alpaca asset lists active+inactive (rubber band #266 universe.json), ETFs dropped",
                       "dev_prices": "Yahoo Finance v8 chart API daily (rubber band #266 cache), cut at 2016-01-29"},
           "symbols_in_universe": len(uni),
           "inactive_symbols_in_universe": sum(v == "inactive" for v in uni.values()),
           "symbols_with_any_dev_bars": len(cover),
           "inactive_symbols_with_any_dev_bars": sum(v == "inactive" for v in cover.values())}
    inwin = [s for s, P in P_by.items() if ((P["dates"] >= SCREEN[0]) & (P["dates"] <= "2016-01-29")).any()
             and (P["dates"] <= SCREEN[1]).sum() >= 200]
    res["symbols_with_200_bars_by_2015"] = len(inwin)
    res["inactive_symbols_with_200_bars_by_2015"] = sum(uni[s] == "inactive" for s in inwin)

    runs = {"P0": dict(trend=True, timestop=True), "P2": dict(trend=False, timestop=True),
            "P3": dict(trend=True, timestop=False)}
    trades = {}
    for name, kw in runs.items():
        rows = []
        for s, P in P_by.items():
            rows += simulate(s, P, *SCREEN, **kw)
        T = pd.DataFrame(rows)
        trades[name] = T
        T.to_csv(os.path.join(DATA, f"trades_screen_{name}.csv"), index=False)
        res[name] = summarize(T, name)
    res["P1"] = "untestable on dev: needs 15:49 one-minute bars; no minute bars exist before 2016 in our data"

    T0 = trades["P0"]
    ov = rsi_overlap(P_by, T0)
    T0 = T0.assign(rsi_overlap=ov)
    res["P0_rsi2_overlap_share"] = round(float(ov.mean()), 4)
    res["P0_ex_rsi2_overlap"] = summarize(T0[~T0.rsi_overlap], "P0 ex RSI(2) overlap")

    # survivorship bound: inactive names with no dev data, imputed at the covered per-symbol trade rate
    miss = res["inactive_symbols_in_universe"] - res["inactive_symbols_with_any_dev_bars"]
    covered = res["symbols_with_any_dev_bars"]
    rate = len(T0) / covered if covered else 0
    imp = miss * rate
    r0 = net_r(T0, 0.001)
    losers = r0[r0 < 0]
    bounds = {}
    for lab, loss in (("-1R", -1.0), ("avg losing P0 trade", float(losers.mean()) if len(losers) else -1.0),
                      ("worst P0 trade", float(r0.min()))):
        bounds[lab] = {"imputed_trades": round(imp, 1), "loss_R": round(loss, 4),
                       "bound_mean_R": round(float((r0.sum() + imp * loss) / (len(r0) + imp)), 4)}
    res["survivorship_bound"] = {"missing_inactive_symbols": int(miss), "trades_per_covered_symbol": round(rate, 3),
                                 "bounds": bounds}

    p0 = res["P0"]
    m = p0["mean_R_0.10"]
    lo = p0["ci95_day_clustered_R_0.10"][0]
    fail = p0["trades"] < 75 or m <= 0.05 or (lo <= 0 <= p0["ci95_day_clustered_R_0.10"][1] and m < 0.10)
    res["screen_rule"] = "stop if P0 at 0.10%/side <= +0.05R, or n < 75, or (CI includes 0 and mean < +0.10R)"
    res["screen"] = "FAIL" if fail else "PASS"
    json.dump(res, open(os.path.join(HERE, "screen_dev.json"), "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))



# ---------------------------------------------------------------- test window (2016+)
import re
D7C = "/workspace/stock-trader/double7-count"
TEST = ("2016-01-01", "2026-11-30")
ETFISH = re.compile(r"proshares|direxion|\bishares|spdr|currencyshares|sprott physical|invesco qqq|invesco db|\betf\b|"
                    r"graniteshares|global x|vaneck|first trust|wisdomtree|ark etf|microsectors", re.I)
NONCOMMON = re.compile(r"acquisition|\bwarrants?\b|\bunits?\b|preferred", re.I)


def test_universe():
    uni = json.load(open(os.path.join(D7C, "universe.json")))
    assets = {x["symbol"]: x for x in json.load(open(os.path.join(D7C, "assets.json")))}
    out, drop = {}, []
    for s, v in uni.items():
        if v == "etf":
            continue
        nm = assets.get(s, {}).get("name") or ""
        if ETFISH.search(nm) or NONCOMMON.search(nm):
            drop.append(s)
            continue
        out[s] = v
    return out, drop


def _load_batches(adj):
    S = {}
    for f in sorted(glob.glob(os.path.join(D7C, adj, "*.json"))):
        S.update(json.load(open(f)))
    return S


def prep_test(sb, rb):
    sb = pd.DataFrame(sb, columns=["d", "o", "h", "l", "c", "v"]).drop_duplicates("d").set_index("d")
    rb = pd.DataFrame(rb, columns=["d", "o", "h", "l", "c", "v"]).drop_duplicates("d").set_index("d")
    df = sb.join(rb[["c", "v"]], rsuffix="_raw", how="inner")
    df = df[(df[["o", "h", "l", "c", "c_raw"]] > 0).all(axis=1)]
    df.index = pd.to_datetime(df.index)
    df = df[df.index <= pd.Timestamp("2026-12-18")].sort_index()
    o, h, l, c = (df[k].values.astype(float) for k in ("o", "h", "l", "c"))
    s = pd.Series(c)
    return dict(dates=df.index, o=o, h=h, l=l, c=c, sma200=s.rolling(200).mean().values,
                lo7=s.rolling(7).min().values, hi7=s.rolling(7).max().values, atr=wilder_atr(h, l, c),
                astraded=df["c_raw"].values.astype(float),
                adv=(df["c_raw"] * df["v_raw"]).rolling(20).mean().values, rsi2=rsi2(c), n=len(df))


def load_spy():
    d = json.load(open(os.path.join(DATA, "alpaca_test", "SPY.json")))
    out = {}
    for adj in ("split", "all"):
        x = pd.DataFrame(d[adj], columns=["d", "o", "h", "l", "c", "v"]).drop_duplicates("d")
        x.index = pd.to_datetime(x.d)
        out[adj] = x[["o", "c"]].astype(float)
    return out


def spy_window_ret(T, spy):
    """SPY return over each trade's holding window: SPY open on entry date -> SPY price at the exit
    (open on exit date when the trade exits at an open, else close)."""
    at_open = T.reason.isin(["high7", "time"]).values
    eo = spy["o"].reindex(pd.to_datetime(T.entry_date)).values
    xo_open = spy["o"].reindex(pd.to_datetime(T.exit_date)).values
    xo_close = spy["c"].reindex(pd.to_datetime(T.exit_date)).values
    xo = np.where(at_open, xo_open, xo_close)
    return xo / eo - 1


def quarter_table(T, cost=0.001):
    q = pd.to_datetime(T.entry_date).dt.to_period("Q")
    g = net_r(T, cost).groupby(q.values)
    return {str(k): [int(len(v)), round(float(v.mean()), 4)] for k, v in g}


def dsr(r, n_trials):
    """Deflated Sharpe ratio (Bailey & Lopez de Prado 2014) on per-trade net R, non-annualised."""
    from scipy import stats
    r = np.asarray(r)
    T = len(r)
    sr = r.mean() / r.std(ddof=1)
    sk, ku = stats.skew(r), stats.kurtosis(r, fisher=False)
    g = 0.5772156649
    # variance of SR estimates across trials unknown a priori; use the estimator variance under the null (1/(T-1))
    vsr = 1.0 / (T - 1)
    sr0 = np.sqrt(vsr) * ((1 - g) * stats.norm.ppf(1 - 1.0 / n_trials) + g * stats.norm.ppf(1 - 1.0 / (n_trials * np.e)))
    z = (sr - sr0) * np.sqrt(T - 1) / np.sqrt(1 - sk * sr + (ku - 1) / 4 * sr ** 2)
    return dict(per_trade_sr=round(float(sr), 4), sr0=round(float(sr0), 4), skew=round(float(sk), 3),
                kurtosis=round(float(ku), 3), n_trials=n_trials, dsr=round(float(stats.norm.cdf(z)), 4))


def random_control(P_by, T0, start, end, trend=True, timestop=True, draws=NDRAW, seed=SEED):
    """Control (a): random entries on eligible days, same names' pool, same exits/costs; draws of len(T0) entries.
    Entries are drawn independently (overlap within a name allowed), matched on the entry-year mix of P0."""
    pool = []
    for s, P in P_by.items():
        for t in eligible_days(P, start, end, trend):
            e = t + 1
            px, x, reason, at_open = exit_trade(P, e, timestop)
            pool.append((P["dates"][e].year, P["o"][e], px, 2.0 * P["atr"][t] / P["o"][e]))
    pool = pd.DataFrame(pool, columns=["year", "entry", "exit", "rfrac"])
    pool["r"] = net_r(pool, 0.001)
    n = len(T0)
    yr_counts = pd.to_datetime(T0.entry_date).dt.year.value_counts().to_dict()
    by_year = {y: g["r"].values for y, g in pool.groupby("year")}
    rng = np.random.default_rng(seed)
    means = []
    for _ in range(draws):
        vals = [rng.choice(by_year[y], size=k, replace=True) for y, k in yr_counts.items() if y in by_year]
        means.append(np.concatenate(vals).mean())
    means = np.array(means)
    obs = float(net_r(T0, 0.001).mean())
    return dict(pool_size=int(len(pool)), draws=draws, random_mean_R=round(float(means.mean()), 4),
                random_p95_R=round(float(np.percentile(means, 95)), 4), p0_mean_R=round(obs, 4),
                p_value=round(float((1 + (means >= obs).sum()) / (draws + 1)), 4))


def test():
    scr = json.load(open(os.path.join(HERE, "screen_dev.json")))
    if scr.get("screen") != "PASS":
        raise SystemExit("screen did not pass; test window stays untouched")
    uni, dropped = test_universe()
    S, R = _load_batches("split"), _load_batches("raw")
    P_by = {}
    for s in sorted(uni):
        if s in S and s in R:
            P = prep_test(S[s], R[s])
            if P["n"] >= 5:
                P_by[s] = P
    spy = load_spy()
    res = {"window": "test", "signals": f"{TEST[0]}..{TEST[1]}",
           "sources": {"universe": "Alpaca asset lists (Stock Trader double7-count/universe.json), ETF/SPAC/warrant/unit/preferred names dropped",
                       "test_prices": "Alpaca SIP daily, split-adjusted + raw (Stock Trader double7-count cache), 2016-01-04..2026-12-17",
                       "spy": "Alpaca SIP daily SPY, split and all adjustments"},
           "symbols_in_universe": len(uni), "names_dropped_etf_spac_etc": len(dropped),
           "inactive_symbols_in_universe": sum(v == "inactive" for v in uni.values()),
           "symbols_with_test_bars": len(P_by),
           "inactive_symbols_with_test_bars": sum(uni[s] == "inactive" for s in P_by)}
    runs = {"P0": dict(trend=True, timestop=True), "P2": dict(trend=False, timestop=True),
            "P3": dict(trend=True, timestop=False)}
    trades = {}
    for name, kw in runs.items():
        rows = []
        for s, P in P_by.items():
            rows += simulate(s, P, *TEST, **kw)
        T = pd.DataFrame(rows)
        trades[name] = T
        T.to_csv(os.path.join(DATA, f"trades_test_{name}.csv"), index=False)
        res[name] = summarize(T, name)
        res[name]["quarters_R_0.10"] = quarter_table(T)
    res["P1"] = "untestable: needs 15:49 ET one-minute SIP bars for ~1,800 names over 2016-2026; not in our data cache"
    T0 = trades["P0"]
    ov = rsi_overlap(P_by, T0)
    T0 = T0.assign(rsi_overlap=ov)
    res["P0_rsi2_overlap_share"] = round(float(ov.mean()), 4)
    res["P0_ex_rsi2_overlap"] = summarize(T0[~T0.rsi_overlap], "P0 ex RSI(2) overlap")
    res["inactive_symbols_traded_P0"] = int(sum(uni.get(s) == "inactive" for s in T0.symbol.unique()))

    r0 = net_r(T0, 0.001)
    sd = float(r0.std(ddof=1))
    de = design_effect(T0, r0)
    req = ((1.96 + 0.84) * sd / 0.2) ** 2 * de
    res["sample"] = dict(n=int(len(T0)), sd_R=round(sd, 4), day_design_effect=round(de, 3),
                         required_n=round(float(req), 1), mde_R=round(float(1.96 * sd * np.sqrt(de) / np.sqrt(len(T0))), 4))
    # SPY excess, halves and full
    ex = {}
    for adj in ("split", "all"):
        sp = spy_window_ret(T0, spy[adj])
        netp = net_pct(T0, 0.001).values / 100
        e = netp - sp
        ed = pd.to_datetime(T0.entry_date)
        ex[adj] = {}
        for lab, m in (("2016-2020", ed <= "2020-12-31"), ("2021-latest", ed >= "2021-01-01"), ("full", ed == ed)):
            m = np.asarray(m)
            ex[adj][lab] = dict(trades=int(m.sum()), mean_net_pct=round(100 * float(netp[m].mean()), 4),
                                mean_spy_pct=round(100 * float(np.nanmean(sp[m])), 4),
                                mean_excess_pct=round(100 * float(np.nanmean(e[m])), 4))
    res["spy_excess"] = ex
    # Jul 2025 - Nov 2026
    ed = pd.to_datetime(T0.entry_date)
    J = T0[(ed >= "2025-07-01") & (ed <= "2026-11-30")]
    res["jul2025_nov2026"] = summarize(J, "P0 Jul2025-Nov2026")
    # post-publication window on its own: dev 2009-2015 + test
    Td = pd.read_csv(os.path.join(DATA, "trades_screen_P0.csv"), parse_dates=["signal_date", "entry_date", "exit_date"])
    PP = pd.concat([Td, T0.drop(columns=["rsi_overlap"])], ignore_index=True)
    res["post_publication_2009_on"] = {f"mean_R_{c*100:.2f}": round(float(net_r(PP, c).mean()), 4) for c in COSTS}
    res["post_publication_2009_on"]["trades"] = int(len(PP))
    res["control_a"] = random_control(P_by, T0, *TEST)
    res["dsr"] = dsr(r0, 1004)
    qt = res["P0"]["quarters_R_0.10"]
    allq = pd.period_range("2016Q1", "2026Q4", freq="Q")
    pos = sum(1 for q in allq if str(q) in qt and qt[str(q)][1] > 0)
    res["quarters_positive"] = [pos, len(allq)]
    yrs = {y: [int(len(g)), round(float(net_r(g, 0.001).mean()), 4)] for y, g in T0.groupby(ed.dt.year)}
    res["by_entry_year_R_0.10"] = yrs

    p0 = res["P0"]
    checks = {
        "sample n>=150 and n>=required_n": len(T0) >= 150 and len(T0) >= req,
        "mean net >= +0.2R at 0.10%": p0["mean_R_0.10"] >= 0.2,
        "day-clustered CI lower > 0": p0["ci95_day_clustered_R_0.10"][0] > 0,
        "positive at 0.10%/side": p0["mean_R_0.10"] > 0,
        "most quarters positive": pos > len(allq) / 2,
        "Jul2025-Nov2026 positive": res["jul2025_nov2026"].get("mean_R_0.10", -1) > 0,
        "both halves beat SPY (all-adjusted)": ex["all"]["2016-2020"]["mean_excess_pct"] > 0 and ex["all"]["2021-latest"]["mean_excess_pct"] > 0,
        "beats control (a) p<0.05": res["control_a"]["p_value"] < 0.05,
        "standard bar: positive at 0.10% (stress 0.15% reported)": p0["mean_R_0.10"] > 0,
    }
    res["checks"] = {k: bool(v) for k, v in checks.items()}
    res["verdict"] = "PASS" if all(checks.values()) else "FAIL"
    json.dump(res, open(os.path.join(HERE, "results_test.json"), "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    {"screen": screen, "test": test}[sys.argv[1]]()
