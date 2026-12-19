#!/usr/bin/env python3
"""Lag 7 megacap 200-day mean-reversion study (PAPER ONLY, simulated money, read-only data).
Implements paper-trading/prereg-lag7-2026-12-18.md (Stock Trader, 2026-12-18) plus Strategy Tester's standard bar.

Usage (data cache in $LAG7_DATA, default /workspace/lag7/data, outside the repo):
  python3 study.py fetch     # Yahoo v8 chart daily (full history, IPO..latest) for the P0 names, SPY, ^IRX, P1 candidates;
                             # Alpaca SIP daily 2016-01-04..latest (adjustment=all/split/raw); SEC EDGAR companyfacts for P1
  python3 study.py run       # builds panels, signals, portfolios, controls, P1; writes results/*.json|csv
Alpaca keys are read from the environment only and never printed.

Sources
  pre-2016 prices : Yahoo Finance v8 chart API (split-adjusted OHLC + adjclose, dividends and splits events)
  2016+ prices    : Alpaca SIP daily bars, adjustment=all (total-return basis); split/raw for the as-traded price
  T-bills         : Yahoo ^IRX (13-week T-bill yield, %); FRED DTB3 refused the request (HTTP 403)
  P1 market caps  : SEC EDGAR XBRL companyfacts shares outstanding (point-in-time by filing date) x as-traded close
"""
import os, sys, re, json, time, gzip, urllib.request, urllib.error, datetime
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("LAG7_DATA", "/workspace/lag7/data")
OUT = os.path.join(HERE, "results")
P0 = "AAPL MSFT GOOGL AMZN NVDA META TSLA".split()
SEC_UA = {"User-Agent": "mondosupreme paper-trading research bot research@mondosupreme.com", "Accept-Encoding": "gzip"}
END = "2026-12-17"

# P1 candidate pool: US-listed companies that were plausibly among the largest US companies by market cap at some
# Jan 1 from 2010 on. Fixed before any P1 result was computed. Share classes of one company are merged.
P1_CANDS = {
    # company: (price ticker, [CIKs])
    "AAPL": ("AAPL", [320193]), "MSFT": ("MSFT", [789019]), "GOOGL": ("GOOGL", [1288776, 1652044]),
    "AMZN": ("AMZN", [1018724]), "NVDA": ("NVDA", [1045810]), "META": ("META", [1326801]),
    "TSLA": ("TSLA", [1318605]), "BRK": ("BRK-B", [1067983]), "XOM": ("XOM", [34088]), "CVX": ("CVX", [93410]),
    "GE": ("GE", [40545]), "IBM": ("IBM", [51143]), "PG": ("PG", [80424]), "JNJ": ("JNJ", [200406]),
    "KO": ("KO", [21344]), "LLY": ("LLY", [59478]), "PFE": ("PFE", [78003]), "UNH": ("UNH", [731766]),
    "V": ("V", [1403161]), "MA": ("MA", [1141391]), "JPM": ("JPM", [19617]), "BAC": ("BAC", [70858]),
    "C": ("C", [831001]), "WFC": ("WFC", [72971]), "GS": ("GS", [886982]), "MS": ("MS", [895421]),
    "AXP": ("AXP", [4962]), "WMT": ("WMT", [104169]), "HD": ("HD", [354950]), "INTC": ("INTC", [50863]),
    "CSCO": ("CSCO", [858877]), "VZ": ("VZ", [732712]), "T": ("T", [732717]), "ORCL": ("ORCL", [1341439]),
    "ADBE": ("ADBE", [796343]), "CRM": ("CRM", [1108524]), "AVGO": ("AVGO", [1730168]), "QCOM": ("QCOM", [804328]),
    "TXN": ("TXN", [97476]), "AMD": ("AMD", [2488]), "NFLX": ("NFLX", [1065280]), "ABBV": ("ABBV", [1551152]),
    "MRK": ("MRK", [310158]), "ABT": ("ABT", [1800]), "TMO": ("TMO", [97745]), "AMGN": ("AMGN", [318154]),
    "BMY": ("BMY", [14272]), "PEP": ("PEP", [77476]), "MCD": ("MCD", [63908]), "COST": ("COST", [909832]),
    "NKE": ("NKE", [320187]), "PM": ("PM", [1413329]), "MO": ("MO", [764180]), "DIS": ("DIS", [1744489]),
    "SBUX": ("SBUX", [829224]), "COP": ("COP", [1163165]), "CAT": ("CAT", [18230]), "HON": ("HON", [773840]),
    "BA": ("BA", [12927]), "MMM": ("MMM", [66740]), "UPS": ("UPS", [1090727]),
}


def _get(url, headers, tries=8):
    for a in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60)
            b = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                b = gzip.decompress(b)
            return b
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(min(120, 5 * (a + 1)))
        except Exception:
            time.sleep(min(60, 5 * (a + 1)))
    raise RuntimeError("fetch failed: " + url.split("?")[0])


def fetch():
    os.makedirs(os.path.join(DATA, "yahoo"), exist_ok=True)
    os.makedirs(os.path.join(DATA, "alpaca"), exist_ok=True)
    os.makedirs(os.path.join(DATA, "edgar"), exist_ok=True)
    tick = sorted({v[0] for v in P1_CANDS.values()} | set(P0) | {"SPY", "^IRX"})
    for s in tick:
        f = os.path.join(DATA, "yahoo", s.replace("^", "") + ".json")
        if os.path.exists(f) and os.path.getsize(f) > 1000:
            continue
        u = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(s)}?period1=0&period2=1797552000"
             "&interval=1d&events=div%2Csplit")
        b = _get(u, {"User-Agent": "Mozilla/5.0"})
        open(f, "wb").write(b)
        time.sleep(0.4)
    H = {"APCA-API-KEY-ID": os.environ["ALPACA_API_KEY_ID"], "APCA-API-SECRET-KEY": os.environ["ALPACA_API_SECRET_KEY"]}
    syms = sorted({v[0] for v in P1_CANDS.values()} | set(P0) | {"SPY"})
    syms = [s.replace("-", ".") for s in syms]
    for adj in ("all", "split", "raw"):
        f = os.path.join(DATA, "alpaca", f"sip_{adj}.json")
        if os.path.exists(f):
            continue
        tok, bars = None, {}
        while True:
            u = ("https://data.alpaca.markets/v2/stocks/bars?symbols=" + ",".join(syms) +
                 f"&timeframe=1Day&start=2016-01-04&end={END}T23:59:00Z&feed=sip&adjustment={adj}&limit=10000"
                 + (f"&page_token={tok}" if tok else ""))
            d = json.loads(_get(u, H))
            for s, b in d["bars"].items():
                bars.setdefault(s, []).extend(b)
            tok = d.get("next_page_token")
            if not tok:
                break
        json.dump(bars, open(f, "w"))
    for comp, (t, ciks) in P1_CANDS.items():
        for cik in ciks:
            f = os.path.join(DATA, "edgar", f"cf_{cik:010d}.json")
            if os.path.exists(f):
                continue
            b = _get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", SEC_UA)
            if b is None:
                print("EDGAR 404", comp, cik)
                continue
            open(f, "wb").write(b)
            time.sleep(0.2)
    print("fetch done")


if __name__ == "__main__" and sys.argv[1] == "fetch":
    import urllib.parse
    fetch()


# ---------------------------------------------------------------- data loading
CUT = pd.Timestamp("2016-01-04")


def yahoo(sym):
    d = json.load(open(os.path.join(DATA, "yahoo", sym.replace("^", "") + ".json")))["chart"]["result"][0]
    idx = pd.to_datetime(d["timestamp"], unit="s", utc=True).tz_convert("America/New_York").normalize().tz_localize(None)
    q = d["indicators"]["quote"][0]
    adj = d["indicators"].get("adjclose", [{}])[0].get("adjclose", q["close"])
    df = pd.DataFrame({"o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"], "adj": adj,
                       "v": q["volume"]}, index=idx, dtype=float)
    df = df[~df.index.duplicated(keep="last")].dropna(subset=["o", "c"])
    spl = []
    for v in (d.get("events", {}).get("splits") or {}).values():
        spl.append((pd.Timestamp(datetime.datetime.fromtimestamp(v["date"], datetime.UTC).date()),
                    float(v["numerator"]) / float(v["denominator"])))
    return df[df.index <= pd.Timestamp(END)], sorted(spl)


_ALP = {}


def alpaca(adj):
    if adj not in _ALP:
        _ALP[adj] = json.load(open(os.path.join(DATA, "alpaca", f"sip_{adj}.json")))
    return _ALP[adj]


def alp(sym, adj):
    b = alpaca(adj).get(sym.replace("-", "."), [])
    df = pd.DataFrame(b)
    if df.empty:
        return df
    df.index = pd.to_datetime(df["t"].str[:10])
    return df[["o", "h", "l", "c", "v"]].astype(float)


def panel(sym):
    """Daily bars on a total-return basis (split + dividend adjusted), spliced: Yahoo adjclose before 2016-01-04,
    Alpaca SIP adjustment=all from 2016-01-04. Alpaca is scaled so its 2016-01-04 close equals Yahoo's adjclose.
    Also returns the as-traded (unadjusted) close for market caps."""
    y, spl = yahoo(sym)
    k = (y["adj"] / y["c"]).replace([np.inf, -np.inf], np.nan).ffill().fillna(1.0)
    out = pd.DataFrame({"o": y["o"] * k, "c": y["adj"]})
    # as-traded close: Yahoo 'c' is split-adjusted; undo splits after each day
    ratio = pd.Series(1.0, index=y.index)
    for dt, r in spl:
        pos = y.index.searchsorted(dt)
        if pos < len(y):
            ratio.iloc[pos] *= r
    after = ratio[::-1].cumprod()[::-1] / ratio  # product of splits strictly after each day
    astr = y["c"] * after
    a_all, a_raw = alp(sym, "all"), alp(sym, "raw")
    info = dict(sym=sym, yahoo_first=str(y.index[0].date()), yahoo_last=str(y.index[-1].date()))
    if len(a_all):
        j = out.join(a_all[["c"]], rsuffix="_a", how="inner")
        j = j[j.index >= CUT]
        scale = float(j["c"].iloc[0] / j["c_a"].iloc[0])
        ry = out["c"].pct_change()
        ra = a_all["c"].pct_change()
        dd = (ry - ra).abs().dropna()
        dd = dd[dd.index > CUT]
        info["overlap_days"] = int(len(dd))
        info["max_abs_daily_tr_diff"] = round(float(dd.max()), 5)
        info["days_tr_diff_gt_1pct"] = [str(x.date()) for x in dd[dd > 0.01].index]
        post = pd.DataFrame({"o": a_all["o"] * scale, "c": a_all["c"] * scale})
        post = post[post.index >= CUT]
        out = pd.concat([out[out.index < CUT], post])
        astr = pd.concat([astr[astr.index < CUT], a_raw["c"][a_raw.index >= CUT]])
    out = out[~out.index.duplicated(keep="last")].sort_index()
    astr = astr[~astr.index.duplicated(keep="last")].sort_index()
    return out, astr, info


def tbill():
    y, _ = yahoo("^IRX")
    s = (y["c"] / 100.0).clip(lower=0)
    return s


# ---------------------------------------------------------------- signals and trades
def indicators(p, sma_n=200):
    c = p["c"]
    sma = c.rolling(sma_n).mean()
    return c.values, sma.values


def gen_trades(sym, p, entry_closes=2, exit_mult=1.05, time_stop=252, start=None, end=None):
    """Signal at close t, fill at open t+1. One position at a time per name.
    Entry: `entry_closes` straight closes below the 200-day SMA.
    Exit: close >= exit_mult * SMA, or `time_stop` sessions held (entry day = session 1); exit at next open.
    A position still open at the end is marked at the last close (reported separately, not a completed trade)."""
    c, sma = indicators(p)
    o = p["o"].values
    dates = p.index
    n = len(p)
    below = np.isfinite(sma) & (c < sma)
    run = np.zeros(n, dtype=bool)
    for t in range(n):
        run[t] = below[t] and (entry_closes == 1 or (t > 0 and below[t - 1]))
    trades = []
    pos, e = False, None
    for t in range(n - 1):
        if not pos:
            if run[t] and (start is None or dates[t + 1] >= pd.Timestamp(start)) and \
                    (end is None or dates[t + 1] <= pd.Timestamp(end)):
                pos, e = True, t + 1
        else:
            held = t - e + 1
            tgt = np.isfinite(sma[t]) and exit_mult is not None and c[t] >= exit_mult * sma[t]
            ts = time_stop is not None and held >= time_stop
            if tgt or ts:
                trades.append(dict(sym=sym, signal_date=dates[e - 1], entry_date=dates[e], exit_date=dates[t + 1],
                                   entry=o[e], exit=o[t + 1], held=held, reason="target" if tgt else "time",
                                   completed=True))
                pos = False
    if pos:
        trades.append(dict(sym=sym, signal_date=dates[e - 1], entry_date=dates[e], exit_date=dates[n - 1],
                           entry=o[e], exit=c[n - 1], held=n - e, reason="open_at_end", completed=False))
    return trades


def trade_net(tr, cost):
    return tr["exit"] * (1 - cost) / (tr["entry"] * (1 + cost)) - 1


# ---------------------------------------------------------------- portfolios
def cash_growth(cal, tb):
    """Growth factor of cash from the prior session close to this session (calendar days / 365 x prior ^IRX yield)."""
    r = tb.reindex(tb.index.union(cal)).ffill().reindex(cal).shift(1).fillna(0.0).values
    days = np.r_[0, np.diff(cal.values).astype("timedelta64[D]").astype(int)]
    return 1.0 + r * days / 365.0


def simulate(panels, calendar, tb, cost, members=None, trades_by_sym=None):
    """Slot portfolio. members: dict year -> list of eligible names (None = all names always eligible).
    trades_by_sym: optional explicit trade list (used by the random-entry control).
    Signals are computed on each name's full history; entries only when the name is a member on the entry date.
    Each new position takes min(1/7 of equity at the open, cash). Exits at the open. Idle cash earns T-bills."""
    syms = list(panels)
    if trades_by_sym is None:
        trades_by_sym = {s: gen_trades(s, panels[s]) for s in syms}
    ent, ext = {}, {}
    for s in syms:
        for tr in trades_by_sym[s]:
            ent.setdefault(tr["entry_date"], []).append((s, tr))
            if tr["completed"]:
                ext.setdefault(tr["exit_date"], []).append(s)
    O = pd.DataFrame({s: panels[s]["o"] for s in syms}).reindex(calendar)
    C = pd.DataFrame({s: panels[s]["c"] for s in syms}).reindex(calendar)
    # valuation price: close, forward-filled for missing bars
    Cv = C.ffill()
    Ov = O.fillna(Cv.shift(1))
    g = cash_growth(calendar, tb)
    cash, pos = 1.0, {}  # pos: sym -> [shares, trade]
    eq_close, invested, npos, taken = [], [], [], []
    for i, d in enumerate(calendar):
        cash *= g[i]
        op = Ov.iloc[i]
        equity_open = cash + sum(v[0] * op[s] for s, v in pos.items())
        for s in ext.get(d, []):
            if s in pos and np.isfinite(op[s]):
                cash += pos[s][0] * op[s] * (1 - cost)
                del pos[s]
        for s, tr in ent.get(d, []):
            if s in pos or not np.isfinite(op[s]):
                continue
            if members is not None and s not in members.get(d.year, []):
                continue
            equity_open = cash + sum(v[0] * op[x] for x, v in pos.items())
            alloc = min(equity_open / 7.0, cash)
            if alloc <= 1e-12:
                continue
            pos[s] = [alloc / (op[s] * (1 + cost)), tr]
            cash -= alloc
            taken.append(tr)
        cl = Cv.iloc[i]
        mv = sum(v[0] * cl[s] for s, v in pos.items())
        eq_close.append(cash + mv)
        invested.append(mv / (cash + mv))
        npos.append(len(pos))
    E = pd.Series(eq_close, index=calendar)
    return dict(equity=E, invested=pd.Series(invested, index=calendar), npos=pd.Series(npos, index=calendar),
                trades=taken)


def buy_hold(panels, calendar, cost, names=None, members=None):
    """Equal-weight buy-and-hold, reset to equal weights at the first session of January and July (at the open),
    same costs. members: dict year -> names (P1); membership changes are applied at the January reset."""
    names = names or list(panels)
    C = pd.DataFrame({s: panels[s]["c"] for s in names}).reindex(calendar)
    O = pd.DataFrame({s: panels[s]["o"] for s in names}).reindex(calendar)
    Cv = C.ffill()
    Ov = O.fillna(Cv.shift(1))
    sh = {s: 0.0 for s in names}
    cash = 1.0
    out = []
    cur = None
    for i, d in enumerate(calendar):
        avail = [s for s in names if np.isfinite(Cv.iloc[i][s]) and np.isfinite(Ov.iloc[i][s])]
        if members is not None:
            avail = [s for s in avail if s in members.get(d.year, [])]
        reset = i == 0 or (d.month in (1, 7) and (calendar[i - 1].month != d.month or calendar[i - 1].year != d.year))
        if members is not None and i > 0 and d.year != calendar[i - 1].year:
            reset = True
        if reset and avail:
            op = Ov.iloc[i]
            val = cash + sum(sh[s] * op[s] for s in names if np.isfinite(op[s]))
            # trade only the difference to equal weights; cost on traded notional; fully invested after reset
            hold = {s_: sh[s_] * op[s_] for s_ in names if sh[s_] and np.isfinite(op[s_])}
            V = cash + sum(hold.values())
            for _ in range(20):  # solve V_after = V - cost * turnover
                tgt = V / len(avail)
                turn = sum(abs(tgt - hold.get(s_, 0.0)) for s_ in set(avail) | set(hold))
                Vn = val - cost * turn
                if abs(Vn - V) < 1e-15:
                    break
                V = Vn
            for s_ in names:
                sh[s_] = (tgt / op[s_]) if s_ in avail else 0.0
            cash = 0.0
        cl = Cv.iloc[i]
        out.append(cash + sum(sh[s] * cl[s] for s in names if sh[s] and np.isfinite(cl[s])))
    return pd.Series(out, index=calendar)


def stats(E, tb, invested=None):
    E = E.dropna()
    if len(E) < 2:
        return {}
    yrs = (E.index[-1] - E.index[0]).days / 365.25
    r = E.pct_change().dropna()
    rf = tb.reindex(tb.index.union(E.index)).ffill().reindex(E.index).shift(1).fillna(0) / 100.0
    ex = r - rf.iloc[1:].values / 252.0
    dd = (E / E.cummax() - 1).min()
    out = dict(start=str(E.index[0].date()), end=str(E.index[-1].date()), total_return=round(float(E.iloc[-1] / E.iloc[0] - 1), 4),
               cagr=round(float((E.iloc[-1] / E.iloc[0]) ** (1 / yrs) - 1), 4) if yrs > 0 else None,
               max_dd=round(float(dd), 4),
               sharpe_excess=round(float(ex.mean() / ex.std() * np.sqrt(252)), 3) if ex.std() > 0 else None,
               vol=round(float(r.std() * np.sqrt(252)), 4))
    if invested is not None:
        inv = invested.reindex(E.index)
        out["avg_invested_frac"] = round(float(inv.mean()), 4)
        out["time_in_market"] = round(float((inv > 0).mean()), 4)
    return out


def window(E, a, b):
    """Equity slice over [a, b], starting from the close before a (so the first day's return is included)."""
    a, b = pd.Timestamp(a), pd.Timestamp(b)
    prev = E[E.index < a]
    s = E[(E.index >= a) & (E.index <= b)]
    if len(prev):
        s = pd.concat([prev.iloc[[-1]], s])
    return s


PERIODS = {
    "full": (None, END),
    "half1_to_2011-11-21": (None, "2011-11-21"),
    "half2_2011-11-22_on": ("2011-11-22", END),
    "dev_before_2016": (None, "2015-12-31"),
    "test_2016_on": ("2016-01-01", END),
    "jul2025_nov2026": ("2025-07-01", "2026-11-30"),
    "post_publication_2026-11-24_on": ("2026-11-24", END),
}


def period_table(res, bh, spy, tb, start):
    rows = {}
    for k, (a, b) in PERIODS.items():
        a = a or str(start.date())
        row = {}
        for nm, E, inv in (("strategy", res["equity"], res["invested"]), ("bh_equal7", bh, None), ("spy", spy, None)):
            row[nm] = stats(window(E, a, b), tb, window(inv, a, b) if inv is not None else None)
        rows[k] = row
    return rows


def quarters(E, B, start):
    e = E[E.index >= start]
    q = e.resample("QE").last()
    prev = pd.concat([e.iloc[[0]], q]).shift(1)
    qr = (q / prev.reindex(q.index) - 1).dropna()
    b = B[B.index >= start]
    qb = b.resample("QE").last()
    pb = pd.concat([b.iloc[[0]], qb]).shift(1)
    qbr = (qb / pb.reindex(qb.index) - 1).dropna()
    df = pd.DataFrame({"strategy": qr, "benchmark": qbr})
    df["excess"] = df.strategy - df.benchmark
    return df


def run_universe(panels, tb, cost, members=None, start=None, trades_by_sym=None):
    cal = sorted(set().union(*[set(p.index) for p in panels.values()]))
    cal = pd.DatetimeIndex(cal)
    cal = cal[cal <= pd.Timestamp(END)]
    if start is not None:
        cal = cal[cal >= pd.Timestamp(start)]
    res = simulate(panels, cal, tb, cost, members=members, trades_by_sym=trades_by_sym)
    bh = buy_hold(panels, cal, cost, members=members)
    return res, bh, cal


# ---------------------------------------------------------------- trade-level statistics
def trade_stats(T, cost, rng_seed=7, boots=2000):
    """T: DataFrame of completed trades with entry/exit prices and entry_date. Returns are net per trade.
    No stop-loss exists, so R is not defined by the rule; net return per trade is reported instead."""
    if len(T) == 0:
        return dict(n=0)
    x = trade_net(T, cost).values
    days = pd.to_datetime(T["entry_date"]).values
    # day-clustered bootstrap: resample entry dates
    ud = np.unique(days)
    groups = {d: x[days == d] for d in ud}
    rng = np.random.default_rng(rng_seed)
    means = []
    for _ in range(boots):
        pick = rng.choice(ud, size=len(ud), replace=True)
        means.append(np.concatenate([groups[d] for d in pick]).mean())
    lo, hi = np.percentile(means, [2.5, 97.5])
    # clusters: entries within 60 calendar days of the cluster start
    ds = np.sort(pd.to_datetime(T["entry_date"]).unique())
    clusters, st = 0, None
    for d in ds:
        if st is None or (pd.Timestamp(d) - st).days > 60:
            clusters += 1
            st = pd.Timestamp(d)
    sd = float(np.std(x, ddof=1)) if len(x) > 1 else float("nan")
    de = len(x) / max(clusters, 1)
    mde = 1.96 * sd * np.sqrt(de) / np.sqrt(len(x)) if len(x) > 1 else None
    trim = float(np.mean(np.sort(x)[int(0.05 * len(x)):len(x) - int(0.05 * len(x))])) if len(x) >= 20 else None
    return dict(n=int(len(x)), clusters_60d=int(clusters), mean_net=round(float(x.mean()), 4),
                median_net=round(float(np.median(x)), 4), sd=round(sd, 4), win_rate=round(float((x > 0).mean()), 4),
                ci95_day_clustered=[round(float(lo), 4), round(float(hi), 4)],
                mde_design_adjusted=round(float(mde), 4) if mde is not None else None,
                trimmed_mean_5pct=round(trim, 4) if trim is not None else None,
                median_hold=float(np.median(T["held"])))


def random_control(panels, T0, cost, draws=1000, seed=11, members=None):
    """Control (a): random entries on the same names, same exit rules, matched to the strategy's completed-trade
    count per name. Random entries are days t where the 200-day SMA exists and t+1 is a session; trades on a name
    may not overlap. Statistic: mean net return per trade."""
    rng = np.random.default_rng(seed)
    obs = float(trade_net(T0, cost).mean())
    prep = {}
    for s, p in panels.items():
        c, sma = indicators(p)
        prep[s] = (p, sma)
    counts = T0.groupby("sym").size().to_dict()
    res = []
    for _ in range(draws):
        vals = []
        for s, k in counts.items():
            p, sma = prep[s]
            n = len(p)
            elig = [t for t in range(n - 1) if np.isfinite(sma[t])]
            if members is not None:
                elig = [t for t in elig if p.index[t + 1].year in members and s in members[p.index[t + 1].year]]
            got, tries, busy = [], 0, []
            target = k
            order = rng.permutation(elig)
            for t in order:
                if len(got) >= target:
                    break
                e = t + 1
                # simulate exit from e
                x = None
                for u in range(e, n - 1):
                    held = u - e + 1
                    if (np.isfinite(sma[u]) and p["c"].values[u] >= 1.05 * sma[u]) or held >= 252:
                        x = u + 1
                        break
                if x is None:
                    continue
                if any(not (x <= a or e > b) for a, b in busy):
                    continue
                busy.append((e, x))
                got.append(p["o"].values[x] * (1 - cost) / (p["o"].values[e] * (1 + cost)) - 1)
            vals += got
        res.append(np.mean(vals) if vals else np.nan)
    res = np.array(res)
    return dict(observed_mean_net=round(obs, 4), control_mean=round(float(np.nanmean(res)), 4),
                control_p95=round(float(np.nanpercentile(res, 95)), 4),
                p_value=round(float(np.nanmean(res >= obs)), 4), draws=draws)


def deflated_sharpe(E, tb, n_trials, var_trials_sr=None):
    """Deflated Sharpe ratio (Bailey & Lopez de Prado 2014) on daily excess returns."""
    from math import erf, sqrt, log, exp, pi
    r = E.pct_change().dropna()
    rf = tb.reindex(tb.index.union(E.index)).ffill().reindex(E.index).shift(1).fillna(0) / 100.0
    ex = (r - rf.iloc[1:].values / 252.0).values
    n = len(ex)
    sr = ex.mean() / ex.std(ddof=1)
    sk = float(pd.Series(ex).skew())
    ku = float(pd.Series(ex).kurt()) + 3
    g = 0.5772156649
    v = var_trials_sr if var_trials_sr is not None else (1.0 / n)
    from statistics import NormalDist
    nd = NormalDist()
    sr0 = sqrt(v) * ((1 - g) * nd.inv_cdf(1 - 1.0 / n_trials) + g * nd.inv_cdf(1 - 1.0 / (n_trials * np.e)))
    z = (sr - sr0) * sqrt(n - 1) / sqrt(1 - sk * sr + (ku - 1) / 4 * sr ** 2)
    return dict(daily_sr=round(float(sr), 4), sr0_daily=round(float(sr0), 4), dsr=round(float(nd.cdf(z)), 4),
                n_trials=n_trials, skew=round(sk, 3), kurtosis=round(ku, 3))


# ---------------------------------------------------------------- P1: point-in-time market caps
MULTI = {"META": [1326801], "BRK": [1067983], "V": [1403161], "MA": [1141391], "UPS": [1090727], "NKE": [320187],
         "DIS": [1001039, 1744489], "GOOGL": [1288776, 1652044]}


def _subs_filings(cik):
    d = json.load(open(os.path.join(DATA, "edgar", "sub", f"CIK{cik:010d}.json")))
    parts = [d["filings"]["recent"]] + [json.load(open(os.path.join(DATA, "edgar", "sub", x["name"])))
                                     for x in d["filings"].get("files", [])]
    rows = []
    for p in parts:
        for i in range(len(p["form"])):
            if p["form"][i] in ("10-K", "10-Q", "10-K/A", "10-Q/A"):
                rows.append(dict(filed=p["filingDate"][i], accepted=p["acceptanceDateTime"][i], form=p["form"][i],
                                 accn=p["accessionNumber"][i]))
    return rows


def _instance_shares(xml):
    """dei:EntityCommonStockSharesOutstanding facts on the latest cover instant, by class member."""
    out = []
    for m in re.finditer(r"<(?:[\w\-]+:)?EntityCommonStockSharesOutstanding\b([^>]*)>([^<]*)<", xml):
        attrs = m.group(1)
        ctx = re.search(r'contextRef="([^"]+)"', attrs)
        if not ctx:
            continue
        cm = re.search(r'<(?:\w+:)?context id="%s"[^>]*>(.*?)</(?:\w+:)?context>' % re.escape(ctx.group(1)), xml, re.S)
        c = cm.group(1) if cm else ""
        inst = re.search(r"<(?:\w+:)?instant>([^<]*)<", c)
        mem = re.findall(r">([^<>\s]*Member)<", c)
        try:
            v = float(m.group(2).strip().replace(",", ""))
        except ValueError:
            continue
        sc = re.search(r'scale="(-?\d+)"', attrs)
        if sc:
            v *= 10 ** int(sc.group(1))
        out.append((inst.group(1) if inst else None, mem[-1] if mem else None, v))
    insts = [x[0] for x in out if x[0]]
    if not insts:
        return None
    li = max(insts)
    cls, undim = {}, None
    for inst, mem, v in out:
        if inst != li:
            continue
        if mem:
            cls[mem] = v
        else:
            undim = v
    return dict(instant=li, undim=undim, classes=cls)


def share_records(comp):
    """Point-in-time share-count records: (accepted datetime UTC, cover instant, share count, source).
    Multi-class companies: sum of dei cover-page counts per class from the filing's XBRL instance (companyfacts drops
    dimensioned facts). Others: dei:EntityCommonStockSharesOutstanding from companyfacts, us-gaap
    CommonStockSharesOutstanding as fallback."""
    t, ciks = P1_CANDS[comp]
    recs = []
    if comp in MULTI:
        for cik in MULTI[comp]:
            for f in _subs_filings(cik):
                p = os.path.join(DATA, "edgar", "inst", f"{cik}_{f['accn']}.xml")
                if not os.path.exists(p) or os.path.getsize(p) == 0:
                    continue
                r = _instance_shares(open(p, encoding="utf-8", errors="replace").read())
                if not r:
                    continue
                cls = dict(r["classes"])
                und = r["undim"]
                if cls:
                    tot = sum(cls.values())
                    # an undimensioned cover count that is not a duplicate of a class or of the total is a class
                    # reported without a member (e.g. Visa/Mastercard class A, Nike class B in some filings)
                    if und and und > 0 and not any(abs(und - v) <= 1e-6 * max(v, 1) for v in list(cls.values()) + [tot]):
                        tot += und
                else:
                    tot = und
                if tot and tot > 0:
                    recs.append(dict(accepted=f["accepted"], instant=r["instant"], shares=tot, src="xbrl_instance",
                                     classes=cls, undim=und))
    else:
        for cik in ciks:
            p = os.path.join(DATA, "edgar", f"cf_{cik:010d}.json")
            if not os.path.exists(p):
                continue
            d = json.load(open(p))
            acc = {f["accn"]: f["accepted"] for f in _subs_filings(cik)}
            for tax, tag, src in (("dei", "EntityCommonStockSharesOutstanding", "companyfacts_dei"),
                                  ("us-gaap", "CommonStockSharesOutstanding", "companyfacts_usgaap")):
                for x in d["facts"].get(tax, {}).get(tag, {}).get("units", {}).get("shares", []):
                    if x.get("form", "").split("/")[0] not in ("10-K", "10-Q", "20-F", "40-F"):
                        continue
                    a = acc.get(x["accn"], x["filed"] + "T23:59:59.000Z")
                    recs.append(dict(accepted=a, instant=x["end"], shares=float(x["val"]), src=src))
        dei = [r for r in recs if r["src"] == "companyfacts_dei"]
        # us-gaap fallback only for dates before the first dei record or where dei is absent
        if dei:
            first = min(r["accepted"] for r in dei)
            recs = dei + [r for r in recs if r["src"] != "companyfacts_dei" and r["accepted"] < first]
    recs = sorted(recs, key=lambda r: r["accepted"])
    # XBRL scale errors (counts filed 1000x off) and zero counts. Compare on a split-consistent basis: each count is
    # multiplied by the splits after its cover date. Drop records > 50x away from the median of the series.
    # Real split jumps in this pool are <= 20x and GE's 2021 reverse split is 1/8; buybacks/issuance are far smaller.
    spl = yahoo(P1_CANDS[comp][0])[1]
    good = [r for r in recs if r["shares"] > 0]
    adj = [r["shares"] * split_factor_between(spl, r["instant"], "2100-01-01") for r in good]
    keep = []
    if adj:
        med = float(np.median(adj))
        for r, a in zip(good, adj):
            if a > 50 * med or a < med / 50:
                SCALE_DROPS.append((comp, r["accepted"][:10], r["shares"]))
                continue
            keep.append(r)
    return keep


SCALE_DROPS = []


def split_factor_between(spl, d1, d2):
    """Product of split ratios with d1 < split date <= d2."""
    f = 1.0
    for dt, r in spl:
        if pd.Timestamp(d1) < dt <= pd.Timestamp(d2):
            f *= r
    return f


def market_caps_jan1(year, panels_astr, splits, records):
    """Market cap per candidate using only filings accepted before Jan 1 00:00 ET (= 05:00 UTC) and the as-traded
    close on the last session of the prior year."""
    cutoff = f"{year}-01-01T05:00:00"
    out = {}
    for comp in P1_CANDS:
        recs = [r for r in records[comp] if r["accepted"] < cutoff]
        if not recs:
            out[comp] = None
            continue
        # latest accepted filing; within it, the record as stored
        last_acc = max(r["accepted"] for r in recs)
        cand = [r for r in recs if r["accepted"] == last_acc]
        r = max(cand, key=lambda r: r["instant"])
        px = panels_astr[comp]
        px = px[px.index < pd.Timestamp(f"{year}-01-01")].dropna()
        if not len(px):
            out[comp] = None
            continue
        pdt = px.index[-1]
        if (pd.Timestamp(f"{year}-01-01") - pdt).days > 10:
            out[comp] = None
            continue
        sh = r["shares"] * split_factor_between(splits[comp], r["instant"], pdt)
        if comp == "BRK":
            # price series is BRK-B; class A = 30 B before the 2010-01-21 50:1 B split, 1,500 B after. Classes stored raw.
            a = sum(v for k, v in (r.get("classes") or {}).items() if "ClassA" in k)
            b = sum(v for k, v in (r.get("classes") or {}).items() if "ClassB" in k)
            ratio = 30.0 if pd.Timestamp(r["instant"]) < pd.Timestamp("2010-01-21") else 1500.0
            sh = (a * ratio + b) * split_factor_between(splits[comp], r["instant"], pdt)
        out[comp] = dict(cap=float(sh * px.iloc[-1]), shares=float(sh), price=float(px.iloc[-1]), price_date=str(pdt.date()),
                         filed=r["accepted"], instant=r["instant"], src=r["src"])
    return out


def build_p1(first_year=2010, last_year=2026):
    astr, splits, panels = {}, {}, {}
    records = {}
    for comp, (t, _) in P1_CANDS.items():
        p, a, info = panel(t)
        panels[comp] = p
        astr[comp] = a
        splits[comp] = yahoo(t)[1]
        records[comp] = share_records(comp)
    members, table, gaps = {}, {}, {}
    for y in range(first_year, last_year + 1):
        caps = market_caps_jan1(y, astr, splits, records)
        miss = [c for c, v in caps.items() if v is None]
        ranked = sorted([(c, v["cap"]) for c, v in caps.items() if v is not None], key=lambda x: -x[1])
        members[y] = [c for c, _ in ranked[:7]]
        table[y] = [(c, round(v / 1e9, 1)) for c, v in ranked[:10]]
        gaps[y] = miss
    return panels, members, table, gaps


# ---------------------------------------------------------------- random-entry control, vectorised exits
def exit_index_map(p):
    """For each entry index e, the exit index (open) under the P0 exit rule, or None if still open at the end."""
    c, sma = indicators(p)
    n = len(p)
    out = [None] * n
    for e in range(1, n):
        x = None
        for u in range(e, n - 1):
            held = u - e + 1
            if (np.isfinite(sma[u]) and c[u] >= 1.05 * sma[u]) or held >= 252:
                x = u + 1
                break
        out[e] = x
    return out


def random_control(panels, counts, cost, draws=1000, seed=11, obs=None, member_years=None):
    """Control (a): random entries on the same names with the same exit rule, matched to the strategy's completed
    trade count per name; trades on one name never overlap. member_years: optional dict sym -> set of years in which
    the name is eligible (P1). Statistic: mean net return per completed trade."""
    rng = np.random.default_rng(seed)
    prep = {}
    for s, p in panels.items():
        c, sma = indicators(p)
        xm = exit_index_map(p)
        elig = [t for t in range(len(p) - 1) if np.isfinite(sma[t]) and xm[t + 1] is not None]
        if member_years is not None:
            elig = [t for t in elig if s in member_years.get(p.index[t + 1].year, [])]
        prep[s] = (p["o"].values, xm, np.array(elig, dtype=int))
    means = []
    for _ in range(draws):
        vals = []
        for s, k in counts.items():
            o, xm, elig = prep[s]
            busy = []
            got = 0
            for t in rng.permutation(elig):
                if got >= k:
                    break
                e = int(t) + 1
                x = xm[e]
                if any(not (x <= a or e > b) for a, b in busy):
                    continue
                busy.append((e, x))
                got += 1
                vals.append(o[x] * (1 - cost) / (o[e] * (1 + cost)) - 1)
        means.append(np.mean(vals) if vals else np.nan)
    means = np.array(means)
    return dict(observed_mean_net=round(float(obs), 4), control_mean=round(float(np.nanmean(means)), 4),
                control_p05=round(float(np.nanpercentile(means, 5)), 4),
                control_p95=round(float(np.nanpercentile(means, 95)), 4),
                p_value=round(float((np.sum(means >= obs) + 1) / (np.sum(~np.isnan(means)) + 1)), 4), draws=draws)


# ---------------------------------------------------------------- full run
def yahoo_only_panel(sym):
    y, _ = yahoo(sym)
    k = (y["adj"] / y["c"]).replace([np.inf, -np.inf], np.nan).ffill().fillna(1.0)
    return pd.DataFrame({"o": y["o"] * k, "c": y["adj"]})


def trades_df(panels, **kw):
    T = pd.DataFrame([t for s in panels for t in gen_trades(s, panels[s], **kw)])
    return T


def quarters_summary(E, B, start, a=None, b=END):
    q = quarters(E, B, start)
    if a:
        q = q[q.index >= pd.Timestamp(a)]
    q = q[q.index <= pd.Timestamp(b) + pd.offsets.QuarterEnd(0)]
    return dict(quarters=int(len(q)), strategy_positive=int((q.strategy > 0).sum()),
                excess_positive=int((q.excess > 0).sum())), q


def run():
    os.makedirs(OUT, exist_ok=True)
    tb = tbill()
    panels, infos = {}, {}
    for s in P0:
        p, _, i = panel(s)
        panels[s] = p
        infos[s] = i
    spyP, _, ispy = panel("SPY")
    start = min(p.index[199] for p in panels.values())
    R = dict(sources=dict(
        pre2016="Yahoo Finance v8 chart API daily, split-adjusted OHLC + adjclose (full history from IPO)",
        from2016="Alpaca SIP daily bars, feed=sip, adjustment=all (split/raw used for as-traded prices)",
        tbill="Yahoo Finance ^IRX (13-week T-bill yield); FRED DTB3 returned HTTP 403",
        p1_shares="SEC EDGAR XBRL: companyfacts dei:EntityCommonStockSharesOutstanding; filing XBRL instances for multi-class companies (META, BRK, V, MA, UPS, NKE, DIS, GOOGL); acceptance times from EDGAR submissions",
        splice="Yahoo before 2016-01-04, Alpaca SIP from 2016-01-04, Alpaca scaled to Yahoo adjclose on 2016-01-04"),
        data_checks=infos | {"SPY": ispy}, portfolio_start=str(start.date()))

    # signal agreement Yahoo-only vs spliced, 2016+
    agree = {}
    for s in P0:
        a = set(pd.DataFrame(gen_trades(s, panels[s])).query("completed").entry_date)
        b = set(pd.DataFrame(gen_trades(s, yahoo_only_panel(s))).query("completed").entry_date)
        a16 = {d for d in a if d >= CUT}
        b16 = {d for d in b if d >= CUT}
        agree[s] = dict(spliced_entries_2016=len(a16), yahoo_entries_2016=len(b16),
                        only_spliced=sorted(str(d.date()) for d in a16 - b16),
                        only_yahoo=sorted(str(d.date()) for d in b16 - a16))
    R["signal_agreement_2016plus"] = agree

    # trade counts and trade-level stats
    T = trades_df(panels)
    Tc = T[T.completed].copy()
    R["trade_counts"] = dict(completed=int(len(Tc)), open_at_end=int((~T.completed).sum()),
                             by_sym=Tc.groupby("sym").size().to_dict(),
                             since_2016=int((Tc.entry_date >= "2016-01-01").sum()),
                             before_2016=int((Tc.entry_date < "2016-01-01").sum()),
                             half1=int((Tc.entry_date < "2011-11-22").sum()),
                             half2=int((Tc.entry_date >= "2011-11-22").sum()),
                             post_publication=int((Tc.entry_date >= "2026-11-24").sum()),
                             time_exits=int((Tc.reason == "time").sum()))
    R["trade_level"] = {}
    for lab, sub in (("all", Tc), ("before_2016", Tc[Tc.entry_date < "2016-01-01"]),
                     ("2016_on", Tc[Tc.entry_date >= "2016-01-01"]),
                     ("half1", Tc[Tc.entry_date < "2011-11-22"]), ("half2", Tc[Tc.entry_date >= "2011-11-22"]),
                     ("jul2025_nov2026", Tc[(Tc.entry_date >= "2025-07-01") & (Tc.entry_date <= "2026-11-30")])):
        R["trade_level"][lab] = {f"cost_{c}": trade_stats(sub, c) for c in (0.0005, 0.0010)}
    T.to_csv(os.path.join(OUT, "p0_trades.csv"), index=False)

    # portfolios
    R["portfolio"] = {}
    curves = {}
    for c in (0.0005, 0.0010):
        res, bh, cal = run_universe(panels, tb, c, start=start)
        spy = buy_hold({"SPY": spyP}, cal, c)
        R["portfolio"][f"cost_{c}"] = period_table(res, bh, spy, tb, cal[0])
        qs, q = quarters_summary(res["equity"], bh, cal[0])
        R["portfolio"][f"cost_{c}"]["quarters_full"] = qs
        qs2, _ = quarters_summary(res["equity"], bh, cal[0], a="2016-01-01")
        R["portfolio"][f"cost_{c}"]["quarters_2016_on"] = qs2
        q.to_csv(os.path.join(OUT, f"p0_quarters_cost{c}.csv"))
        curves[f"p0_{c}"] = res["equity"]
        curves[f"bh_{c}"] = bh
        curves[f"spy_{c}"] = spy
        if c == 0.0010:
            R["dsr_p0_daily_excess"] = deflated_sharpe(res["equity"], tb, n_trials=5)
            R["p0_trades_taken_by_portfolio"] = len(res["trades"])
    pd.DataFrame(curves).to_csv(os.path.join(OUT, "p0_equity_curves.csv"))

    # control (a)
    counts = Tc.groupby("sym").size().to_dict()
    R["control_random_entries"] = {f"cost_{c}": random_control(panels, counts, c, draws=1000,
                                                              obs=float(trade_net(Tc, c).mean()))
                                   for c in (0.0005, 0.0010)}
    Tc16 = Tc[Tc.entry_date >= "2016-01-01"]

    # pre-declared variants P2-P4 on P0 universe (informational; only P0 can pass)
    V = {"P2_entry_1_close": dict(entry_closes=1), "P3_exit_10pct": dict(exit_mult=1.10),
         "P4_no_time_stop": dict(time_stop=None)}
    R["variants"] = {}
    for nm, kw in V.items():
        Tv = trades_df(panels, **kw)
        Tvc = Tv[Tv.completed]
        tbs = {s: [t for t in Tv.to_dict("records") if t["sym"] == s] for s in panels}
        res, bh, cal = run_universe(panels, tb, 0.0010, start=start, trades_by_sym=tbs)
        spy = buy_hold({"SPY": spyP}, cal, 0.0010)
        pt = period_table(res, bh, spy, tb, cal[0])
        R["variants"][nm] = dict(
            completed=int(len(Tvc)), since_2016=int((Tvc.entry_date >= "2016-01-01").sum()),
            trade_all_cost_0_001=trade_stats(Tvc, 0.0010),
            portfolio_cost_0_001={k: {nm2: {kk: v.get(kk) for kk in ("cagr", "max_dd", "sharpe_excess")}
                                      for nm2, v in row.items()} for k, row in pt.items()})

    # P1
    p1_panels, members, table, gaps = build_p1()
    R["p1_membership"] = {str(y): members[y] for y in members}
    R["p1_top10_caps_busd"] = {str(y): table[y] for y in table}
    R["p1_missing_caps"] = {str(y): gaps[y] for y in gaps}
    R["p1_scale_errors_dropped"] = SCALE_DROPS
    p1_start = pd.Timestamp("2010-01-04")
    T1 = trades_df(p1_panels)
    T1 = T1[T1.completed & T1.apply(lambda r: r.sym in members.get(r.entry_date.year, []), axis=1)]
    R["p1_trade_counts"] = dict(completed=int(len(T1)), since_2016=int((T1.entry_date >= "2016-01-01").sum()),
                               by_sym=T1.groupby("sym").size().to_dict())
    R["p1_trade_level"] = {f"cost_{c}": trade_stats(T1, c) for c in (0.0005, 0.0010)}
    R["p1_trade_level_2016_on"] = {f"cost_{c}": trade_stats(T1[T1.entry_date >= "2016-01-01"], c) for c in (0.0005, 0.0010)}
    R["p1_portfolio"] = {}
    for c in (0.0005, 0.0010):
        res, bh, cal = run_universe(p1_panels, tb, c, members=members, start=p1_start)
        spy = buy_hold({"SPY": spyP}, cal, c)
        pt = {}
        for k, (a, b) in {"full_2010_on": (None, END), "dev_2010_2015": (None, "2015-12-31"),
                          "test_2016_on": ("2016-01-01", END), "jul2025_nov2026": ("2025-07-01", "2026-11-30"),
                          "post_publication_2026-11-24_on": ("2026-11-24", END)}.items():
            a = a or str(cal[0].date())
            pt[k] = {nm: stats(window(E, a, b), tb, window(inv, a, b) if inv is not None else None)
                     for nm, E, inv in (("strategy", res["equity"], res["invested"]), ("bh_pit_top7", bh, None),
                                        ("spy", spy, None))}
        qs, q = quarters_summary(res["equity"], bh, cal[0])
        pt["quarters_full"] = qs
        R["p1_portfolio"][f"cost_{c}"] = pt
        pd.DataFrame({"p1": res["equity"], "bh_pit_top7": bh, "spy": spy}).to_csv(
            os.path.join(OUT, f"p1_equity_curves_cost{c}.csv"))
        q.to_csv(os.path.join(OUT, f"p1_quarters_cost{c}.csv"))
    T1.to_csv(os.path.join(OUT, "p1_trades.csv"), index=False)
    R["p1_control_random_entries"] = random_control(p1_panels, T1.groupby("sym").size().to_dict(), 0.0010, draws=1000,
                                                   obs=float(trade_net(T1, 0.0010).mean()), member_years=members)
    json.dump(R, open(os.path.join(OUT, "results.json"), "w"), indent=1, default=str)
    print("run done")


if __name__ == "__main__" and sys.argv[1] == "run":
    run()
