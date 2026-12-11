"""Study 3: position sizing / risk Monte Carlo on existing R-multiple trade streams.
Paper / simulated money only. Read-only on all inputs; touches no ledger, rule or gate.

Model
- Path = sequence of whole trading DAYS drawn with replacement from a stream's days
  (day-clustered block bootstrap), keeping every trade of a drawn day in time order,
  until 5,000 stream trades.
- Equity is marked to market at each event. An open trade's P&L is interpolated linearly
  in time between its entry (0) and its exit (final R). Intraday overlap is kept
  (36% of v1.1 entries occur while another position is open; max 2 concurrent).
- Sizing at entry on MTM equity E:
    shares = floor(f * E / |entry - stop|)            (whole shares)
    cap 1: buying power  shares <= floor((L * E - open notional) / entry)
    cap 2: position cap  shares <= floor(poscap * E / entry)      (if the rule has one)
  0 shares => trade skipped.
- Portfolio-limit variant: v1.1 limits max 3 entries/day, max 2 open, -4% realized daily stop.
- Drawdown-scaled: risk halved while E <= 0.9 * peak (peak of MTM equity), restored at a new high.
"""
import json, math
import numpy as np
import pandas as pd
from numba import njit

START = 1000.0
GOAL = 1_000_000.0
N_TRADES = 5000
PATHS = 10000
SEED = 20261210
SNAP = (250, 1000, 2500, 5000)
MAXC = 3  # concurrent slots

RULES = {
    "ff_0.5":            dict(f=0.005, L=1.0),
    "ff_1":              dict(f=0.01,  L=1.0),
    "ff_2":              dict(f=0.02,  L=1.0),
    "dt_v1.1_2pct_4xBP": dict(f=0.02,  L=4.0),
    "swing_25_cash":     dict(f=0.25,  L=1.0),
    "swing_50_cash":     dict(f=0.50,  L=1.0),
    "ff2_poscap25":      dict(f=0.02,  L=1.0, poscap=0.25),
    "ff1_poscap25":      dict(f=0.01,  L=1.0, poscap=0.25),
    "dd_scaled_2pct":    dict(f=0.02,  L=1.0, dd_trig=0.10, dd_mult=0.5),
}

def _t(s):
    h, m = str(s).split(":")[:2]
    return int(h) * 60 + int(m)

def build_days(df, intraday=True):
    """Flatten days into event arrays. Event arrays: kind (0 entry, 1 exit), trade idx in day, time."""
    ev_kind, ev_tr, ev_t, day_start = [], [], [], [0]
    price, rps, rr, t_in, t_out, tr_start = [], [], [], [], [], [0]
    for day, g in df.groupby("date", sort=True):
        g = g.sort_values("entryEt") if intraday else g
        evs = []
        for i, r in enumerate(g.itertuples()):
            te = _t(r.entryEt) if intraday else 0
            tx = _t(r.exitEt) if intraday else 1
            if tx <= te:
                tx = te + 1
            price.append(float(r.entry)); rps.append(float(abs(r.entry - r.stop)))
            rr.append(float(r.r)); t_in.append(te); t_out.append(tx)
            evs.append((te, 0, i)); evs.append((tx, 1, i))
        evs.sort(key=lambda x: (x[0], x[1]))  # exits before entries at the same minute
        for t, k, i in evs:
            ev_kind.append(k); ev_tr.append(i); ev_t.append(t)
        day_start.append(len(ev_kind)); tr_start.append(len(price))
    return dict(ev_kind=np.array(ev_kind, np.int64), ev_tr=np.array(ev_tr, np.int64),
                ev_t=np.array(ev_t, np.float64), day_start=np.array(day_start, np.int64),
                price=np.array(price), rps=np.array(rps), rr=np.array(rr),
                t_in=np.array(t_in, np.float64), t_out=np.array(t_out, np.float64),
                tr_start=np.array(tr_start, np.int64))

@njit(cache=True)
def _floor(x):
    return math.floor(x + 1e-9)

@njit(cache=True)
def simulate(ev_kind, ev_tr, ev_t, day_start, price, rps, rr, t_in, t_out, tr_start,
             seq, f0, L, poscap, dd_trig, dd_mult, limits, shift, n_trades, snap):
    P = seq.shape[0]
    H = seq.shape[1]
    NS = len(snap)
    eq_snap = np.full((P, NS), np.nan)
    mdd = np.zeros(P)
    ruin50 = np.zeros(P, np.bool_); ruin20 = np.zeros(P, np.bool_)
    hit = np.zeros(P, np.bool_); hit_trade = np.full(P, -1)
    eff_risk = np.zeros(P); pos_pct = np.zeros(P)
    taken = np.zeros(P, np.int64); skipped = np.zeros(P, np.int64); stream = np.zeros(P, np.int64)
    end_eq = np.zeros(P)
    max_day = 3 if limits else 10**6
    max_open = 2 if limits else 10**6
    dstop = -0.04 if limits else -1e9
    for p in range(P):
        realized_total = 0.0
        peak = START
        dd_on = False
        done = False
        # open slots
        o_id = np.full(MAXC, -1)
        o_sh = np.zeros(MAXC); o_pnl = np.zeros(MAXC); o_not = np.zeros(MAXC)
        o_tin = np.zeros(MAXC); o_tout = np.zeros(MAXC); o_used = np.zeros(MAXC, np.bool_)
        for k in range(H):
            if done:
                break
            d = seq[p, k]
            sod = START + realized_total
            for s in range(MAXC):
                o_used[s] = False  # flat overnight
            realized_day = 0.0
            n_ent_day = 0
            for e in range(day_start[d], day_start[d + 1]):
                i = ev_tr[e]
                ti = tr_start[d] + i
                tm = ev_t[e]
                # MTM equity
                unreal = 0.0; open_not = 0.0; n_open = 0
                for s in range(MAXC):
                    if o_used[s]:
                        fr = (tm - o_tin[s]) / (o_tout[s] - o_tin[s])
                        if fr < 0: fr = 0.0
                        if fr > 1: fr = 1.0
                        unreal += o_pnl[s] * fr
                        open_not += o_not[s]
                        n_open += 1
                E = START + realized_total + unreal
                if ev_kind[e] == 0:
                    if stream[p] >= n_trades:
                        continue
                    stream[p] += 1
                    allowed = (n_ent_day < max_day) and (n_open < max_open) and (realized_day >= dstop * sod) and (E > 0)
                    if not allowed:
                        continue
                    n_ent_day += 1
                    f = f0
                    if dd_trig > 0:
                        if E >= peak:
                            dd_on = False
                        elif E <= peak * (1 - dd_trig):
                            dd_on = True
                        if dd_on:
                            f = f0 * dd_mult
                    sh = _floor(f * E / rps[ti])
                    bp = L * E - open_not
                    if bp < 0: bp = 0.0
                    cap = _floor(bp / price[ti])
                    if sh > cap: sh = cap
                    if poscap > 0:
                        cap2 = _floor(poscap * E / price[ti])
                        if sh > cap2: sh = cap2
                    if sh < 1:
                        skipped[p] += 1
                        continue
                    slot = -1
                    for s in range(MAXC):
                        if not o_used[s]:
                            slot = s; break
                    o_used[slot] = True
                    o_id[slot] = i
                    o_sh[slot] = sh
                    o_pnl[slot] = sh * rps[ti] * (rr[ti] + shift)
                    o_not[slot] = sh * price[ti]
                    o_tin[slot] = t_in[ti]; o_tout[slot] = t_out[ti]
                    taken[p] += 1
                    eff_risk[p] += sh * rps[ti] / E
                    pos_pct[p] += sh * price[ti] / E
                else:
                    # find slot for this trade: match entry time and ... use trade identity via stored arrays
                    # slots store times; identify by entry time + we store trade id in o_sh sign? use separate id
                    slot = -1
                    for s in range(MAXC):
                        if o_used[s] and o_id[s] == i:
                            slot = s; break
                    if slot < 0:
                        continue
                    realized_total += o_pnl[slot]
                    realized_day += o_pnl[slot]
                    o_used[slot] = False
                    # equity after exit (at tm)
                    unreal = 0.0
                    for s in range(MAXC):
                        if o_used[s]:
                            fr = (tm - o_tin[s]) / (o_tout[s] - o_tin[s])
                            if fr < 0: fr = 0.0
                            if fr > 1: fr = 1.0
                            unreal += o_pnl[s] * fr
                    E2 = START + realized_total + unreal
                    if E2 > peak: peak = E2
                    ddv = 1 - E2 / peak
                    if ddv > mdd[p]: mdd[p] = ddv
                    if E2 < 0.5 * START: ruin50[p] = True
                    if E2 < 0.2 * START: ruin20[p] = True
                    if (not hit[p]) and E2 >= GOAL:
                        hit[p] = True; hit_trade[p] = stream[p]
                    for q in range(NS):
                        if stream[p] >= snap[q] and np.isnan(eq_snap[p, q]):
                            eq_snap[p, q] = E2
                    if stream[p] >= n_trades:
                        done = True
        end_eq[p] = START + realized_total
    return eq_snap, mdd, ruin50, ruin20, hit, hit_trade, eff_risk, pos_pct, taken, skipped, stream, end_eq

def load_v11(which):
    f = {"test": "/workspace/dt-backtest/results/trades_test_cov85.csv",
         "dev": "/workspace/dt-backtest/results/trades_dev_cov85.csv"}[which]
    d = pd.read_csv(f)
    d = d[(d.variant == "V0_baseline_v1.1") & (np.isclose(d.cost, 0.0005))]
    return d.sort_values(["date", "entryEt"]).reset_index(drop=True)

def run_rule(D, seq, rule, limits=False, shift=0.0):
    args = (D["ev_kind"], D["ev_tr"], D["ev_t"], D["day_start"], D["price"], D["rps"], D["rr"],
            D["t_in"], D["t_out"], D["tr_start"], seq)
    return simulate(*args, rule["f"], rule["L"], rule.get("poscap", 0.0), rule.get("dd_trig", 0.0),
                    rule.get("dd_mult", 1.0), limits, shift, N_TRADES, np.array(SNAP, np.int64))

def summarize(res):
    eq_snap, mdd, r50, r20, hit, hit_trade, eff, pos, taken, skipped, stream, end_eq = res
    tk = np.maximum(taken, 1)
    out = dict(
        mdd_median_pct=round(float(np.median(mdd)) * 100, 1),
        mdd_p95_pct=round(float(np.percentile(mdd, 95)) * 100, 1),
        ruin_below50_pct=round(float(r50.mean()) * 100, 2),
        ruin_below20_pct=round(float(r20.mean()) * 100, 2),
        p_reach_1M_5000tr_pct=round(float(hit.mean()) * 100, 3),
        median_trades_to_1M_among_hits=(int(np.median(hit_trade[hit])) if hit.any() else None),
        avg_eff_risk_pct=round(float(np.mean(eff / tk)) * 100, 3),
        avg_position_pct=round(float(np.mean(pos / tk)) * 100, 1),
        skipped_zero_share_pct=round(float(skipped.sum() / max(stream.sum(), 1)) * 100, 1),
        limit_blocked_pct=round(float((stream.sum() - taken.sum() - skipped.sum()) / max(stream.sum(), 1)) * 100, 1),
    )
    for q, s in enumerate(SNAP):
        v = eq_snap[:, q]
        out[f"median_eq_{s}"] = round(float(np.nanmedian(v)), 0)
        out[f"p5_eq_{s}"] = round(float(np.nanpercentile(v, 5)), 0)
    return out

def main():
    results = {}
    meta = {}
    for which in ["test", "dev"]:
        df = load_v11(which)
        D = build_days(df, True)
        nd = len(D["day_start"]) - 1
        tpd = len(df) / nd
        horizon_days = int(math.ceil(N_TRADES / tpd * 1.15)) + 10
        rng = np.random.default_rng(SEED)
        seq = rng.integers(0, nd, size=(PATHS, horizon_days)).astype(np.int64)
        mean_r = float(df.r.mean())
        meta[which] = dict(n=len(df), days=nd, trades_per_day=round(tpd, 3), mean_r=round(mean_r, 4),
                           sd_r=round(float(df.r.std()), 4), horizon_days=horizon_days)
        scens = [("realistic", 0.0), ("hyp_+0.2R", 0.20 - mean_r)]
        if which == "test":
            scens.append(("zero_edge", -mean_r))
        for scen, shift in scens:
            for limits in ([False, True] if which == "test" else [False]):
                for rname, rule in RULES.items():
                    res = run_rule(D, seq, rule, limits, shift)
                    lab = f"v11_{which}|{scen}|{'v1.1_limits' if limits else 'no_limits'}|{rname}"
                    results[lab] = summarize(res)
                    print(lab, json.dumps(results[lab]), flush=True)
    json.dump(dict(meta=meta, results=results), open("results_sizing_mc.json", "w"), indent=1)

if __name__ == "__main__":
    main()
