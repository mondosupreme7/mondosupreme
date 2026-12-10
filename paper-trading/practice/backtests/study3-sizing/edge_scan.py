"""Study 3 add-on: what per-trade edge (mean R) would make $1M plausible, by sizing rule.
Fractional-share, sequential approximation: E_next = E * (1 + min(f, L*s, poscap) * R), s = stop distance / price.
Edge scenarios shift every trade's R by a constant (same dispersion/shape). Day-clustered bootstrap, same seed as mc_sizing.
"""
import json, math
import numpy as np, pandas as pd
from numba import njit
import mc_sizing as m

EDGES = [-0.05, 0.0, 0.0394, 0.05, 0.10, 0.15, 0.20, 0.30]
FR = {  # fractional-share rules: (f, L, poscap)
    "ff_0.5": (0.005, 1.0, 0.0), "ff_1": (0.01, 1.0, 0.0), "ff_2": (0.02, 1.0, 0.0),
    "dt_v1.1_2pct_4xBP": (0.02, 4.0, 0.0), "swing_cash_100pct": (0.25, 1.0, 0.0),
    "ff_poscap25": (0.02, 1.0, 0.25),
}

@njit(cache=True)
def frac_sim(day_start, sfrac, rr, seq, f, L, poscap, shift, n_trades, goal_mult):
    P = seq.shape[0]; H = seq.shape[1]
    hit = np.zeros(P, np.bool_); hit_t = np.full(P, -1)
    ruin50 = np.zeros(P, np.bool_); mdd = np.zeros(P); endn = np.zeros(P)
    logsum = 0.0; cnt = 0
    for p in range(P):
        E = 1.0; peak = 1.0; n = 0; done = False
        for k in range(H):
            if done: break
            d = seq[p, k]
            for i in range(day_start[d], day_start[d + 1]):
                if n >= n_trades: done = True; break
                s = sfrac[i]
                x = f
                if L * s < x: x = L * s
                if poscap > 0 and poscap * s < x: x = poscap * s
                mult = 1 + x * (rr[i] + shift)
                if mult < 0: mult = 0.0
                E *= mult; n += 1
                if E > peak: peak = E
                dd = 1 - E / peak
                if dd > mdd[p]: mdd[p] = dd
                if E < 0.5: ruin50[p] = True
                if (not hit[p]) and E >= goal_mult:
                    hit[p] = True; hit_t[p] = n
        endn[p] = E
    return hit, hit_t, ruin50, mdd, endn

def main():
    out = {}
    for which in ["test", "dev"]:
        df = m.load_v11(which)
        df = df.assign(sf=(df.entry - df.stop).abs() / df.entry)
        days = list(df.groupby("date", sort=True))
        ds = [0]; sf = []; rr = []
        for _, g in days:
            sf += list(g.sf); rr += list(g.r); ds.append(len(sf))
        ds = np.array(ds, np.int64); sf = np.array(sf); rr = np.array(rr)
        tpd = len(sf) / len(days)
        H = int(math.ceil(m.N_TRADES / tpd * 1.15)) + 10
        seq = np.random.default_rng(m.SEED).integers(0, len(days), size=(m.PATHS, H)).astype(np.int64)
        base = rr.mean()
        for edge in EDGES:
            shift = edge - base
            for rn, (f, L, pc) in FR.items():
                hit, hit_t, r50, mdd, endn = frac_sim(ds, sf, rr, seq, f, L, pc, shift, m.N_TRADES, 1000.0)
                g = float(np.median(np.log(np.maximum(endn, 1e-300))) / m.N_TRADES)
                key = f"{which}|edge={edge:+.4f}|{rn}"
                out[key] = dict(p_reach_1M_pct=round(float(hit.mean()) * 100, 2),
                                median_trades_to_1M_among_hits=(int(np.median(hit_t[hit])) if hit.any() else None),
                                median_log_growth_per_trade=round(g, 6),
                                trades_for_median_path_to_1M=(int(math.log(1000) / g) if g > 0 else None),
                                ruin_below50_pct=round(float(r50.mean()) * 100, 2),
                                mdd_median_pct=round(float(np.median(mdd)) * 100, 1),
                                median_end_multiple=round(float(np.median(endn)), 3))
    json.dump(out, open("results_edge_scan.json", "w"), indent=1)
    rows = []
    for k, v in out.items():
        a, b, c = k.split("|"); rows.append(dict(stream=a, edge=b, rule=c, **v))
    pd.DataFrame(rows).to_csv("results_edge_scan.csv", index=False)

if __name__ == "__main__":
    main()
