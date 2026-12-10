"""Study 2: opening-gap fade vs continuation + SPY 200d regime. Rules: PREREGISTRATION-gap-2026-12-10.md.
Usage: gap_sim.py dev|test.  Paper only, not advice. No orders."""
import sys, os, json, hashlib
import numpy as np, pandas as pd
from datetime import date
PREREG = '/workspace/strategy-audit/paper-trading/practice/backtests/PREREGISTRATION-gap-2026-12-10.md'
OUT = '/workspace/gap-study/results'; os.makedirs(OUT, exist_ok=True)
W = {'dev': (date(2024, 6, 3), date(2025, 6, 30)), 'test': (date(2025, 7, 1), date(2026, 11, 30))}
win = sys.argv[1]
assert os.path.exists(PREREG), 'pre-register first'
if win == 'test':
    mk = f'{OUT}/.gap_test_ran'
    assert not os.path.exists(mk), 'test window already run'
    open(mk, 'w').write('ran')
X = pd.read_pickle('/workspace/gap-study/panel.pkl'); P = X['P']; ok = X['ok']
spy23 = pd.DataFrame(json.load(open('/workspace/gap-study/spy_2023.json')))
spy23['date'] = pd.to_datetime(spy23['t'].str[:10]).dt.date
S = sorted(set(spy23.date) | set(X['sessions']))
o, h, l, c, v = [P[k].reindex(S) for k in 'ohlcv']
spy = pd.concat([spy23.set_index('date')['c'], P['c']['SPY']]); spy = spy[~spy.index.duplicated()].reindex(S)
s200 = spy.rolling(200, min_periods=200).mean()
riskoff = (spy.shift(1) < s200.shift(1)).where(s200.shift(1).notna())
pc = c.shift(1); adv = v.shift(1).rolling(63, min_periods=40).mean() * pc
gap = o / pc - 1
cols = [s for s in c.columns if ok.get(s)]
o, h, l, c, pc, adv, gap = [x[cols] for x in (o, h, l, c, pc, adv, gap)]
a, b = W[win]
inwin = np.array([a <= d <= b for d in S])
sessions = [d for d in S if a <= d <= b]
liq = ((adv >= 50e6) & (pc >= 5)).values & inwin[:, None]
gu = liq & (gap.values >= 0.03); gd = liq & (gap.values <= -0.03)
ro = riskoff.values
STOP = 0.04
O, H, L, C = o.values, h.values, l.values, c.values
Sidx = {d: i for i, d in enumerate(S)}

def simulate(mask, side, c_side, hold):
    """side +1 long / -1 short (array or scalar). hold=1 same-day, 5 = exit close of 5th session."""
    ii, jj = np.nonzero(mask)
    n = len(ii)
    raw = O[ii, jj]
    side = np.full(n, side) if np.isscalar(side) else side
    entry = raw * (1 + side * c_side)
    stop = raw * (1 - side * STOP)
    risk = np.abs(entry - stop)
    exitp = np.full(n, np.nan); reason = np.array([''] * n, dtype=object)
    done = np.zeros(n, bool)
    for k in range(hold):
        t = ii + k; valid = t < len(S)
        tt = np.minimum(t, len(S) - 1)
        hi, lo, op, cl = H[tt, jj], L[tt, jj], O[tt, jj], C[tt, jj]
        nodata = ~valid | np.isnan(cl)
        # sessions with no bar: carry (skip) unless last
        if k > 0:
            gapthru = (~done) & (~nodata) & np.where(side > 0, op <= stop, op >= stop)
            exitp[gapthru] = op[gapthru]; reason[gapthru] = 'stop gap-through'; done |= gapthru
        touch = (~done) & (~nodata) & np.where(side > 0, lo <= stop, hi >= stop)
        exitp[touch] = stop[touch]; reason[touch] = 'stop'; done |= touch
        last = (k == hold - 1)
        if last:
            fin = (~done) & (~nodata)
            exitp[fin] = cl[fin]; reason[fin] = 'close'; done |= fin
            # data ended: use last available close before
            miss = (~done)
            for q in np.nonzero(miss)[0]:
                kk = k
                while kk >= 0 and (ii[q] + kk >= len(S) or np.isnan(C[ii[q] + kk, jj[q]])): kk -= 1
                exitp[q] = C[ii[q] + kk, jj[q]]; reason[q] = 'end of data'; done[q] = True
    ex = exitp * (1 - side * c_side)
    r = side * (ex - entry) / risk
    return pd.DataFrame(dict(date=[str(S[i]) for i in ii], symbol=[cols[j] for j in jj], side=np.where(side > 0, 'long', 'short'),
                             gapPct=np.round(100 * gap.values[ii, jj], 3), entry=entry, stop=stop, exit=exitp, exitReason=reason, r=r,
                             spyRiskOff=ro[ii]))

VAR = {
    'G1_gap_up_fade_short': lambda cs: simulate(gu, -1, cs, 1),
    'G2_gap_down_fade_long': lambda cs: simulate(gd, +1, cs, 1),
    'G3_gap_continuation': lambda cs: pd.concat([simulate(gu, +1, cs, 1), simulate(gd, -1, cs, 1)], ignore_index=True),
    'G4_gap_up_fade_short_riskoff': lambda cs: simulate(gu & (ro == True)[:, None], -1, cs, 1),
    'G5_gap_up_fade_short_riskon': lambda cs: simulate(gu & (ro == False)[:, None], -1, cs, 1),
    'G6_gap_down_long_5session': lambda cs: simulate(gd, +1, cs, 5),
}
COSTS = [0.0005, 0.0010]
sess_str = [str(d) for d in sessions]
rng = np.random.default_rng(20261210)
def boot(t):
    per = t.groupby('date')['r'].agg(['sum', 'count']).reindex(sess_str, fill_value=0)
    s, n = per['sum'].values, per['count'].values
    idx = rng.integers(0, len(s), size=(10000, len(s)))
    Sm, N = s[idx].sum(1), n[idx].sum(1)
    m = Sm[N > 0] / N[N > 0]
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))
def q(dt): d = date.fromisoformat(dt); return f'{d.year}Q{(d.month - 1) // 3 + 1}'
allq = sorted({q(s_) for s_ in sess_str})
summary = dict(window=win, sessions=len(sessions), quarters=allq, preregSha256=hashlib.sha256(open(PREREG, 'rb').read()).hexdigest(),
               simSha256=hashlib.sha256(open(__file__, 'rb').read()).hexdigest(), variants={})
allt = []
for vn, fn in VAR.items():
    rec = {}
    for cs in COSTS:
        t = fn(cs); t = t.assign(variant=vn, cost=cs); allt.append(t)
        lo, hi = boot(t)
        w = t[t.r > 0.05].r; ls = t[t.r < -0.05].r
        tq = t.assign(q=t.date.map(q))
        rec[f'cost{int(cs*1e4)}bp'] = dict(n=len(t), winPct=round(100 * len(w) / len(t), 1), avgWinR=round(w.mean(), 3), avgLossR=round(ls.mean(), 3),
            expR=round(t.r.mean(), 4), ci95=[round(lo, 4), round(hi, 4)], tradeDays=int(t.date.nunique()),
            byQuarter={k: dict(n=int(len(g)), expR=round(g.r.mean(), 4)) for k, g in tq.groupby('q')},
            byExit={k: dict(n=int(len(g)), expR=round(g.r.mean(), 3)) for k, g in t.groupby('exitReason')})
    a5, a10 = rec['cost5bp'], rec['cost10bp']
    pos = sum(1 for k in allq if a5['byQuarter'].get(k, {}).get('expR', 0) > 0)
    checks = {'n>=150': a5['n'] >= 150, 'expR>=+0.20 @0.05%': a5['expR'] >= 0.20, 'CI low>0 @0.05%': a5['ci95'][0] > 0,
              'expR>0 @0.10%': a10['expR'] > 0, f'positive quarters {pos}/{len(allq)} (most)': pos > len(allq) / 2}
    rec['passBar'] = dict(checks=checks, positiveQuarters=f'{pos}/{len(allq)}', PASS=all(checks.values()))
    summary['variants'][vn] = rec
pd.concat(allt, ignore_index=True).to_csv(f'{OUT}/trades_gap_{win}.csv', index=False)
json.dump(summary, open(f'{OUT}/summary_gap_{win}.json', 'w'), indent=1, default=str)
print(f'window {win}: {len(sessions)} sessions, quarters {allq}')
for vn, rec in summary['variants'].items():
    a5, a10 = rec['cost5bp'], rec['cost10bp']
    qs = ' '.join(f"{k} {vv['expR']:+.3f}({vv['n']})" for k, vv in a5['byQuarter'].items())
    print(f"{vn} | n {a5['n']} | win {a5['winPct']} | expR5 {a5['expR']:+.3f} | CI {a5['ci95']} | expR10 {a10['expR']:+.3f} | Q {rec['passBar']['positiveQuarters']} {qs} | {'PASS' if rec['passBar']['PASS'] else 'FAIL'} | exits {a5['byExit']}")
