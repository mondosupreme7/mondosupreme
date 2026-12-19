#!/usr/bin/env python3
"""Daily rubber band mean-reversion study (paper only, simulated money). Implements PREREG.md in this folder.

Usage:
  python3 study.py fetch-dev     # universe from Alpaca asset lists (active+inactive, listed exchanges);
                                 # Yahoo Finance daily (yfinance, auto_adjust=False, actions=True) 2003-01-01..2016-01-29
  python3 study.py screen        # post-publication screen: P0 on dev only (signals 2005-01-01..2015-12-31)
  python3 study.py fetch-test    # Alpaca SIP daily, adjustment=all, split and raw, 2016-01-04..latest (only if screen passes)
  python3 study.py test          # one test run, 2016+ (only if screen passes)
Data caches live outside the repo in $RB_DATA (default /workspace/rubber-band/data). Alpaca keys are read from env only.
"""
import os, sys, json, re
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("RB_DATA", "/workspace/rubber-band/data")
ETFS = ["SPY", "QQQ", "IWM", "DIA", "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC"]
EXCH = {"NYSE", "NASDAQ", "ARCA", "AMEX", "BATS"}
NOT_COMMON = re.compile(r"\bETF\b|\bETN\b|Fund|Warrants?|\bUnits?\b|Preferred|\bPfd\b|\bRights?\b|\bNotes?\b|Debenture|%",
                        re.I)
DEV = ("2005-01-01", "2015-12-31")
TEST = ("2016-01-01", "2026-11-30")
SCREEN_MIN_R, SCREEN_MIN_N = 0.05, 75


def universe():
    """Listed US symbols (active and inactive) from the Alpaca asset list, minus obvious non-common-stock names.
    Blank-name inactive symbols are kept (the liquidity screen decides eligibility). Plus the fixed ETF list."""
    import urllib.request
    p = os.path.join(DATA, "alpaca_assets.json")
    if not os.path.exists(p):
        H = {"APCA-API-KEY-ID": os.environ["ALPACA_API_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_API_SECRET_KEY"]}
        a = []
        for st in ("active", "inactive"):
            req = urllib.request.Request(
                f"https://paper-api.alpaca.markets/v2/assets?status={st}&asset_class=us_equity", headers=H)
            a += json.load(urllib.request.urlopen(req, timeout=60))
        json.dump(a, open(p, "w"))
    a = json.load(open(p))
    out = {}
    for x in a:
        s = x["symbol"]
        if x["exchange"] not in EXCH or not re.fullmatch(r"[A-Z]{1,5}", s):
            continue
        if x.get("name") and NOT_COMMON.search(x["name"]):
            continue
        out[s] = x["status"]
    for e in ETFS:
        out[e] = "etf"
    return out


def fetch_dev():
    """Yahoo v8 chart API directly (yfinance hit HTTP 429 rate limits and silently dropped symbols).
    Full history 2003-01-01..latest is requested so split events after 2016 are known (needed to rebuild the
    as-traded close for the $10 screen); bars are cut at 2016-01-29 when loaded. One checkpoint file per symbol;
    HTTP 429/5xx are retried with backoff and never saved as 'no data'."""
    import urllib.request, urllib.error, time, datetime
    os.makedirs(os.path.join(DATA, "dev_chart"), exist_ok=True)
    uni = universe()
    json.dump(uni, open(os.path.join(DATA, "universe.json"), "w"))
    syms = sorted(uni)
    stats = {"ok": 0, "nodata": 0}
    for i, s in enumerate(syms):
        f = os.path.join(DATA, "dev_chart", f"{s}.pkl")
        if os.path.exists(f):
            continue
        u = (f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1041379200&period2=1797552000"
             "&interval=1d&events=div%2Csplit")
        o, tries = None, 0
        while True:
            try:
                o = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}),
                                                     timeout=30))
                break
            except urllib.error.HTTPError as e:
                if e.code in (404, 400):
                    o = None
                    break
                tries += 1
                print(f"{s}: HTTP {e.code}, retry {tries}", flush=True)
                time.sleep(min(300, 20 * tries))
                if tries > 12:
                    raise
            except Exception as e:
                tries += 1
                print(f"{s}: {type(e).__name__}, retry {tries}", flush=True)
                time.sleep(min(120, 10 * tries))
                if tries > 12:
                    raise
        df, splits = None, []
        res = (o or {}).get("chart", {}).get("result")
        if res and res[0].get("timestamp"):
            r = res[0]
            q = r["indicators"]["quote"][0]
            idx = pd.to_datetime([datetime.datetime.fromtimestamp(t, datetime.UTC).date() for t in r["timestamp"]])
            adj = r["indicators"].get("adjclose", [{}])[0].get("adjclose", q["close"])
            df = pd.DataFrame({"Open": q["open"], "High": q["high"], "Low": q["low"], "Close": q["close"],
                               "Adj Close": adj, "Volume": q["volume"]}, index=idx, dtype=float)
            df = df[~df.index.duplicated(keep="last")]
            for v in (r.get("events", {}).get("splits") or {}).values():
                splits.append((str(datetime.datetime.fromtimestamp(v["date"], datetime.UTC).date()),
                               float(v["numerator"]) / float(v["denominator"])))
        pd.to_pickle(dict(bars=df, splits=splits), f)
        stats["ok" if df is not None else "nodata"] += 1
        if i % 100 == 0:
            print(f"{i}/{len(syms)} {stats}", flush=True)
        time.sleep(0.25)
    print("done", stats, flush=True)


def load_dev():
    import glob
    out = {}
    for f in sorted(glob.glob(os.path.join(DATA, "dev_chart", "*.pkl"))):
        s = os.path.basename(f)[:-4]
        x = pd.read_pickle(f)
        df = x["bars"]
        if df is None or not len(df):
            continue
        df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
        spl = pd.Series(0.0, index=df.index)
        for d, rr in x["splits"]:
            ts = pd.Timestamp(d)
            # attach each split to the first bar on/after its date
            pos = df.index.searchsorted(ts)
            if pos < len(df):
                spl.iloc[pos] = (spl.iloc[pos] if spl.iloc[pos] > 0 else 1.0) * rr
        df["Stock Splits"] = spl
        # split factor for splits strictly after each day, computed on the FULL history (incl. splits after 2016)
        ratio = spl.where(spl > 0, 1.0).values
        after = np.ones(len(df))
        run = 1.0
        for i in range(len(df) - 1, -1, -1):
            after[i] = run
            run *= ratio[i]
        df["split_after"] = after
        df = df[df.index <= pd.Timestamp("2016-01-29")]
        if len(df):
            out[s] = df
    return out


def prep(df):
    """Indicators on adjusted prices; as-traded close and dollar volume for the eligibility screen."""
    df = df.copy()
    df.index = pd.to_datetime(df.index).tz_localize(None) if getattr(df.index, "tz", None) is not None else pd.to_datetime(df.index)
    c_raw = df["Close"]
    adj = df["Adj Close"] if "Adj Close" in df else c_raw
    k = (adj / c_raw).replace([np.inf, -np.inf], np.nan).ffill().fillna(1.0)
    o, h, l, c = df["Open"] * k, df["High"] * k, df["Low"] * k, adj
    spl = df["Stock Splits"] if "Stock Splits" in df else pd.Series(0.0, index=df.index)
    if "split_after" in df:
        after = df["split_after"].values
    else:
        ratio = spl.where(spl > 0, 1.0).values
        after = np.ones(len(df))
        run = 1.0
        for i in range(len(df) - 1, -1, -1):
            after[i] = run
            run *= ratio[i]
    astraded = c_raw.values * after
    dv = (c_raw * df["Volume"]).rolling(20).mean()  # split factors cancel in close*volume
    sma = c.rolling(20).mean()
    sd = c.rolling(20).std(ddof=0)
    z = (c - sma) / sd.where(sd > 0)
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1).to_numpy(copy=True)
    tr[0] = (h - l).values[0]
    atr = np.full(len(df), np.nan)
    if len(df) > 15:
        atr[14] = np.nanmean(tr[1:15])
        for i in range(15, len(df)):
            atr[i] = (atr[i - 1] * 13 + tr[i]) / 14
    dlt = c.diff()
    up, dn = dlt.clip(lower=0).values, (-dlt).clip(lower=0).values
    rsi = np.full(len(df), np.nan)
    if len(df) > 3:
        au, ad = np.nanmean(up[1:3]), np.nanmean(dn[1:3])
        rsi[2] = 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)
        for i in range(3, len(df)):
            au = (au + up[i]) / 2
            ad = (ad + dn[i]) / 2
            rsi[i] = 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)
    return dict(dates=df.index, o=o.values, h=h.values, l=l.values, c=c.values, sma=sma.values, z=z.values,
                atr=atr, astraded=astraded, adv=dv.values, rsi2=rsi, n=len(df))


def simulate(sym, P, start, end, zthr=-2.0, exit_mode="z", spy_ok=None, signal_fn=None):
    o, h, l, c, z, atr = P["o"], P["h"], P["l"], P["c"], P["z"], P["atr"]
    dates, n = P["dates"], P["n"]
    trades = []
    busy_until = -1  # last session index on which the symbol is still held at the open
    for t in range(n - 1):
        sd_ = dates[t]
        if sd_ < pd.Timestamp(start) or sd_ > pd.Timestamp(end):
            continue
        if not (np.isfinite(z[t]) and np.isfinite(atr[t]) and np.isfinite(P["adv"][t])):
            continue
        if not (P["astraded"][t] > 10 and P["adv"][t] >= 1e8):
            continue
        if signal_fn is None:
            if not z[t] <= zthr:
                continue
        elif not signal_fn(P, t):
            continue
        if spy_ok is not None and not spy_ok.get(sd_, False):
            continue
        e = t + 1
        if e <= busy_until:
            continue
        entry = o[e]
        R = 2.0 * atr[t]
        stop = entry - R
        if not (R > 0) or entry <= stop:
            continue
        exit_px, reason, x, sched = None, None, None, None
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
            if exit_mode == "z":
                if np.isfinite(z[d]) and z[d] >= -0.5:
                    sched = "mean"
            else:
                if c[d] >= P["sma"][d]:
                    sched = "mean"
            if d - e + 1 >= 10 and sched is None:
                sched = "time"
            d += 1
        if exit_px is None:
            exit_px, reason, x = c[n - 1], "end_of_data", n - 1
            busy_until = n
        else:
            busy_until = x - 1 if reason in ("mean", "time", "stop_gap") else x
        trades.append(dict(symbol=sym, signal_date=sd_.date().isoformat(), entry_date=dates[e].date().isoformat(),
                           exit_date=dates[x].date().isoformat(), entry=entry, stop=stop, exit=exit_px, R=R,
                           reason=reason))
    return trades


def net_r(tr, cost):
    return (tr["exit"] * (1 - cost) - tr["entry"] * (1 + cost)) / tr["R"]


def screen():
    uni = json.load(open(os.path.join(DATA, "universe.json")))
    bars = load_dev()
    rows, cover = [], {}
    for s, df in bars.items():
        if s not in uni:
            continue
        P = prep(df)
        cover[s] = uni[s]
        rows += simulate(s, P, *DEV)
    T = pd.DataFrame(rows)
    T.to_csv(os.path.join(DATA, "trades_screen_dev.csv"), index=False)
    res = dict(window="dev", signals=f"{DEV[0]}..{DEV[1]}", source="Yahoo Finance v8 chart API daily (split-adjusted OHLC + adjclose, split events)",
               symbols_in_universe=len(uni), symbols_with_dev_data=len(cover),
               inactive_symbols_in_universe=sum(v == "inactive" for v in uni.values()),
               inactive_symbols_with_dev_data=sum(v == "inactive" for v in cover.values()),
               n=int(len(T)))
    if len(T):
        for cst in (0.0005, 0.0010, 0.0015):
            res[f"exp_r_{cst*100:.2f}"] = round(float(net_r(T, cst).mean()), 4)
        res["win_rate_010"] = round(float((net_r(T, 0.001) > 0).mean()), 4)
        res["symbols_traded"] = int(T.symbol.nunique())
        res["reasons"] = T.reason.value_counts().to_dict()
        res["by_year_010"] = {k: [int(len(g)), round(float(net_r(g, 0.001).mean()), 4)]
                             for k, g in T.groupby(T.signal_date.str[:4])}
    e10 = res.get("exp_r_0.10", float("-inf"))
    res["screen"] = "FAIL" if (res["n"] < SCREEN_MIN_N or e10 <= SCREEN_MIN_R) else "PASS"
    json.dump(res, open(os.path.join(HERE, "screen_dev.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"fetch-dev": fetch_dev, "screen": screen}[sys.argv[1]]()
