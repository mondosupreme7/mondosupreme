"""Q4 2026 quarterly decay check of the 5-ETF 200-day trend rule (decay-check-2026q4).

Copy of the Jan 1, 2027 check script (/workspace/qdecay-0101/decay.py). Only the input, helper
and output paths were changed, to be relative to this folder. Simulated paper trading only.
"""

import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

# Input: Robinhood daily bars saved as {symbol: [{d,o,h,l,c,...}]}. Not committed (raw prices).
#   python3 study.py /path/to/rh_daily_all.json
DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "rh_daily_all.json"
raw = json.load(open(DATA))
UNIVERSE = ["SPY", "QQQ", "IWM", "TLT", "GLD"]
rows = []
for s in UNIVERSE:
    for b in raw[s]:
        rows.append((s, b["d"], b["o"], b["h"], b["l"], b["c"]))
d = pd.DataFrame(rows, columns=["sym", "date", "o", "h", "l", "c"])
O = d.pivot(index="date", columns="sym", values="o").sort_index()[UNIVERSE]
H = d.pivot(index="date", columns="sym", values="h").sort_index()[UNIVERSE]
Lw = d.pivot(index="date", columns="sym", values="l").sort_index()[UNIVERSE]
C = d.pivot(index="date", columns="sym", values="c").sort_index()[UNIVERSE]
assert O.notna().all().all()

def corwin_schultz(h, l, c):
    h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(h)
    out = np.full(n, np.nan)
    for i in range(1, n):
        # overnight adjustment as in common CS implementation used by r2lib? we'll compare later
        hi = max(h[i], h[i-1]); lo = min(l[i], l[i-1])
        beta = np.log(h[i]/l[i])**2 + np.log(h[i-1]/l[i-1])**2
        gamma = np.log(hi/lo)**2
        denom = 3 - 2*np.sqrt(2)
        alpha = (np.sqrt(2*beta) - np.sqrt(beta))/denom - np.sqrt(gamma/denom)
        spread = 2*(np.exp(alpha)-1)/(1+np.exp(alpha))
        out[i] = max(spread, 0.0)
    return out

# Use repo r2lib if importable
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "round2"))  # frozen r2lib.corwin_schultz
from r2lib import corwin_schultz as cs_repo

spread = pd.DataFrame({
    s: pd.Series(cs_repo(H[s], Lw[s], C[s]), index=C.index).rolling(21, min_periods=10).mean().shift(1)
    for s in UNIVERSE
}).fillna(0.0)

SMA = 200
WEIGHT = 0.20
sma = C.rolling(SMA).mean()
month_end = C.index.to_series().groupby(C.index.str[:7]).transform("max") == C.index
sig_days = list(C.index[month_end.values])
target = {}
for t in sig_days:
    target[t] = {s: (WEIGHT if (pd.notna(sma.at[t, s]) and C.at[t, s] > sma.at[t, s]) else 0.0) for s in UNIVERSE}

print("SMA first valid", sma.dropna(how="any").index[0])
print("signals:")
for t in sig_days:
    if t >= "2025-10-01":
        held = [s for s in UNIVERSE if target[t][s] > 0]
        detail = ", ".join(f"{s} c={C.at[t,s]:.2f} sma={sma.at[t,s]:.2f}" for s in UNIVERSE)
        print(t, "held", held, "|", detail)

def simulate(start, end, slip, use_spread):
    days = list(C.index[(C.index >= start) & (C.index <= end)])
    cash, sh = 1.0, {s: 0.0 for s in UNIVERSE}
    eq = []
    orders = []
    prev_sig = [t for t in sig_days if t < days[0]]
    pending = target[prev_sig[-1]] if prev_sig else None
    pending_sig = prev_sig[-1] if prev_sig else None
    # holdings state for episodes
    held_flag = {s: False for s in UNIVERSE}
    # monthly sleeve records
    months = []
    open_month = None  # dict

    def equity_at_open(t):
        return cash + sum(sh[s] * O.at[t, s] for s in UNIVERSE)

    for i, t in enumerate(days):
        if pending is not None:
            val = equity_at_open(t)
            # close previous month record at this open, before trading? 
            # The month's holding return ends at this rebalance open.
            if open_month is not None:
                for s in UNIVERSE:
                    rec = open_month["sleeves"].get(s)
                    if rec is None:
                        continue
                    # mark sleeve at this open
                    rec["exit_px"] = float(O.at[t, s])
                    rec["exit_date"] = t
                    rec["exit_kind"] = "rebalance_open"
                open_month["end_equity_open"] = val
            fills = []
            for s in UNIVERSE:
                want = pending[s] * val / O.at[t, s]
                dq = want - sh[s]
                if abs(dq) > 1e-12:
                    notional = abs(dq) * O.at[t, s]
                    spr = float(spread.at[t, s]) if use_spread else 0.0
                    cost = notional * (slip + spr / 2.0)
                    cash -= dq * O.at[t, s] + cost
                    sh[s] = want
                    side = "buy" if dq > 0 else "sell"
                    orders.append(dict(date=t, sym=s, side=side, notional=notional, cost=cost, signal=pending_sig))
                    fills.append(dict(sym=s, side=side, notional=notional, cost=cost, dq=dq))
                else:
                    fills.append(dict(sym=s, side="none", notional=0.0, cost=0.0, dq=0.0))
            # finalize previous month costs that occur at this boundary:
            # sell-to-cash cost belongs to the month that just ended.
            # resize while staying invested: the boundary trade starts the next month, charge next month.
            if open_month is not None:
                for f in fills:
                    s = f["sym"]
                    rec = open_month["sleeves"].get(s)
                    was = open_month["held"][s]
                    now = pending[s] > 0
                    if was and not now and f["cost"]:
                        rec["cost"] += f["cost"]
                        rec["cost_notional_base"] = rec.get("cost_notional_base")
                # compute returns
                for s, rec in open_month["sleeves"].items():
                    px0 = rec["entry_px"]
                    px1 = rec["exit_px"]
                    gross = px1 / px0 - 1.0
                    # cost as fraction of sleeve start value
                    base = rec["start_value"]
                    rec["gross"] = gross
                    rec["cost_frac"] = (rec["cost"] / base) if base else 0.0
                    rec["net"] = gross - rec["cost_frac"]
                    months.append(rec)
                open_month = None
            # start new month sleeves for targets held
            open_month = {"start": t, "signal": pending_sig, "held": {s: pending[s] > 0 for s in UNIVERSE}, "sleeves": {}}
            # equity after costs
            val_after = cash + sum(sh[s] * O.at[t, s] for s in UNIVERSE)
            for s in UNIVERSE:
                if pending[s] > 0:
                    start_value = sh[s] * O.at[t, s]
                    # entry/rebalance cost at this open if this sleeve traded
                    c0 = 0.0
                    for f in fills:
                        if f["sym"] == s:
                            # if previously held and still held, resize cost charged here
                            # if newly entered, entry cost charged here
                            # if sold, not starting
                            c0 = f["cost"]
                    open_month["sleeves"][s] = dict(
                        sym=s, entry_date=t, signal=pending_sig, entry_px=float(O.at[t, s]),
                        start_value=float(start_value), cost=float(c0), month=t[:7]
                    )
            pending = None
        eq.append(cash + sum(sh[s] * C.at[t, s] for s in UNIVERSE))
        if t in target and i + 1 < len(days):
            pending = target[t]
            pending_sig = t
    # mark open month at final close
    if open_month is not None:
        last = days[-1]
        for s, rec in open_month["sleeves"].items():
            rec["exit_px"] = float(C.at[last, s])
            rec["exit_date"] = last
            rec["exit_kind"] = "mark_close"
            gross = rec["exit_px"] / rec["entry_px"] - 1.0
            base = rec["start_value"]
            rec["gross"] = gross
            rec["cost_frac"] = (rec["cost"] / base) if base else 0.0
            rec["net"] = gross - rec["cost_frac"]
            rec["open_at_end"] = True
            months.append(rec)
    E = pd.Series(eq, index=days, name="strategy")
    return E, pd.DataFrame(orders), pd.DataFrame(months)

def clustered_lb(dates, vals, reps=10000, seed=20261214):
    df = pd.DataFrame({"d": list(dates), "v": np.asarray(vals, float)})
    df = df[np.isfinite(df.v)]
    if len(df) == 0:
        return None
    per = df.groupby("d")["v"].agg(["sum", "count"])
    s = per["sum"].values
    n = per["count"].values
    if len(s) < 2:
        return dict(n=int(len(df)), days=int(len(s)), mean=float(df.v.mean()), lb=None, note="fewer than 2 days")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(reps, len(s)))
    m = s[idx].sum(1) / n[idx].sum(1)
    return dict(n=int(len(df)), days=int(len(s)), mean=float(df.v.mean()),
                lb=float(np.percentile(m, 2.5)), hi=float(np.percentile(m, 97.5)))

def port_stats(E):
    # daily returns, first day from entry equity 1.0 to first close
    r = pd.concat([pd.Series([E.iloc[0] / 1.0 - 1.0], index=[E.index[0]]), E.pct_change().dropna()])
    # quarters
    q = r.groupby(pd.PeriodIndex(pd.to_datetime(r.index), freq="Q")).apply(lambda x: float((1+x).prod()-1))
    return dict(
        sessions=int(len(E)),
        total_return=float(E.iloc[-1] - 1.0),
        mean_daily=float(r.mean()),
        quarters={str(k): round(float(v), 6) for k, v in q.items()},
        positive_quarters=int((q > 0).sum()),
        n_quarters=int(len(q)),
    )

windows = {
    "trailing_12m": ("2025-12-31", "2026-12-31"),
    "forward_extended": ("2026-12-14", "2026-12-31"),
    "trailing_from_2026_01_02": ("2026-01-02", "2026-12-31"),
}

report = {}
for wname, (a, b) in windows.items():
    report[wname] = {}
    for label, slip, use_spread in [
        ("0.05", 0.0005, False),
        ("0.10", 0.0010, False),
        ("frozen_0.05_plus_half_cs", 0.0005, True),
    ]:
        E, orders, months = simulate(a, b, slip, use_spread)
        ps = port_stats(E)
        if len(months):
            lb = clustered_lb(months["entry_date"], months["net"])
            by_m = months.groupby("entry_date").agg(n=("net","size"), mean_net=("net","mean")).reset_index()
        else:
            lb = None
            by_m = pd.DataFrame()
        report[wname][label] = dict(
            window=[a, b, str(E.index[0]), str(E.index[-1])],
            orders=int(len(orders)),
            sleeve_months=int(len(months)),
            expectancy_net=None if not len(months) else float(months["net"].mean()),
            expectancy_gross=None if not len(months) else float(months["gross"].mean()),
            lb=lb,
            portfolio=ps,
            cost_paid=float(orders["cost"].sum()) if len(orders) else 0.0,
            months=months.to_dict(orient="records") if len(months) else [],
            order_rows=orders.to_dict(orient="records") if len(orders) else [],
        )

# print compact
for wname, block in report.items():
    print("\n====", wname, "====")
    for label, res in block.items():
        lb = res["lb"]
        print(label, "orders", res["orders"], "sleeve_months", res["sleeve_months"],
              "exp_net", None if res["expectancy_net"] is None else round(res["expectancy_net"], 6),
              "exp_gross", None if res["expectancy_gross"] is None else round(res["expectancy_gross"], 6),
              "lb", None if not lb else {k: (round(v, 6) if isinstance(v, float) else v) for k, v in lb.items()},
              "port_ret", round(res["portfolio"]["total_return"], 6),
              "mean_daily", round(res["portfolio"]["mean_daily"], 6),
              "q", res["portfolio"]["quarters"],
              "cost", round(res["cost_paid"], 6),
              "span", res["window"])
        if label == "0.10":
            for m in res["months"]:
                print("  ", m["sym"], m["entry_date"], "->", m["exit_date"], m["exit_kind"],
                      "gross", round(m["gross"], 5), "net", round(m["net"], 5), "cost", round(m["cost_frac"], 5))

Path(__file__).resolve().parent.joinpath("decay_report.json").write_text(json.dumps(report, default=str))  # full output, git-ignored
print("wrote report")
