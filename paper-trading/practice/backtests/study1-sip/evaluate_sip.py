"""SIP re-measurement of study 1 (not a new variant; nothing tuned). Same sim.py, same variants, same windows, same costs,
same bootstrap and pass bar as evaluate.py; only the bars come from data/days_sip (Alpaca SIP 1-minute).
Usage: evaluate_sip.py dev|test [min_cov] [or|engine]. rvol mode 'or' = first-5-minute volume ratio only (identical to the IEX spec);
'engine' = max(premarket ratio, first-5-minute ratio) as the live engine computes it (premarket volume is real on SIP).
Original docstring: Step 4: run variants over a window at two cost levels; day-clustered bootstrap; quarters; pass bar.
Usage: evaluate.py dev|test [min_cov]. The test window refuses to run unless results/PREREGISTRATION.md exists,
and writes a marker so it is run once. Paper only, not advice."""
import sys, os, glob, pickle, json, hashlib
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__)); import sim
from datetime import date
from concurrent.futures import ProcessPoolExecutor
W = {'dev': (date(2024, 6, 1), date(2025, 6, 30)), 'test': (date(2025, 7, 1), date(2026, 11, 30))}
win = sys.argv[1]; min_cov = float(sys.argv[2]) if len(sys.argv) > 2 else 0.85; mode = sys.argv[3] if len(sys.argv) > 3 else 'or'
RES = '/workspace/dt-backtest/results_sip'; os.makedirs(RES, exist_ok=True)
tag = f'{win}_cov{int(min_cov*100)}_{mode}'
import pandas as _pd
def _watch(day, min_cov):
    rows = []
    for r in day['candidates']:
        if r['coverage'] < min_cov: continue
        if mode == 'engine':
            vals = [x for x in (r.get('pmRvol'), r.get('orRvol')) if x is not None and x == x]
            rv = max(vals, default=None)
        else:
            rv = r.get('orRvol')
        if rv is None or rv != rv or rv < sim.D.R['min_rvol']: continue
        rows.append(dict(r, rvol=rv))
    rows.sort(key=lambda r: abs(r['gapPct']) * min(r['rvol'] or 1, 10), reverse=True)
    return rows[:sim.D.R['max_watch']]
sim.watchlist = _watch
a, b = W[win]
files = sorted(f for f in glob.glob('/workspace/dt-backtest/data/days_sip/*.pkl') if a <= date.fromisoformat(os.path.basename(f)[:10]) <= b)
COSTS = [0.0005, 0.0010]

def one(f):
    day = pickle.load(open(f, 'rb')); out = []; blk = []
    for vn, var in sim.VARIANTS.items():
        for c in COSTS:
            tr, bl = sim.run_day(day, var, c, min_cov=min_cov)
            for t in tr:
                out.append(dict(variant=vn, cost=c, date=str(t['date']), symbol=t['symbol'], side=t['side'], setup=t['setup'],
                                entry=round(t['entry'], 4), stop=t['plannedStop'], exit=round(t['exit'], 4), exitReason=t['exitReason'],
                                entryEt=t['entryDt'].strftime('%H:%M'), exitEt=t['exitDt'].strftime('%H:%M'), qty=t['qty'],
                                stopPct=round(100 * t['stopPct'], 3), r=round(t['r'], 4), pnl=round(t['pnl'], 2),
                                gapPct=t['gapPct'], rvol=t['rvol'], coverage=t['coverage']))
            for k, v in bl.items(): blk.append(dict(variant=vn, cost=c, date=str(day['date']), reason=k, n=v))
    wl = sim.watchlist(day, min_cov)
    return out, blk, dict(date=str(day['date']), gapCands=day['nGapCands'], rvolOk=len(day['candidates']), watch=len(wl),
                          lowCov=sum(1 for r in day['candidates'] if r['coverage'] < min_cov))

trades, blocks, days = [], [], []
with ProcessPoolExecutor(6) as ex:
    for o, bl, dinfo in ex.map(one, files, chunksize=4):
        trades += o; blocks += bl; days.append(dinfo)
T = pd.DataFrame(trades); Dd = pd.DataFrame(days)
T.to_csv(f'{RES}/trades_{tag}.csv', index=False); Dd.to_csv(f'{RES}/days_{tag}.csv', index=False)
pd.DataFrame(blocks).groupby(['variant', 'cost', 'reason'])['n'].sum().reset_index().to_csv(f'{RES}/blocked_{tag}.csv', index=False)
sessions = sorted(Dd.date)
rng = np.random.default_rng(20261209)
def boot(t):
    per = t.groupby('date')['r'].agg(['sum', 'count']).reindex(sessions, fill_value=0)
    s, n = per['sum'].values, per['count'].values
    idx = rng.integers(0, len(s), size=(10000, len(s)))
    S, N = s[idx].sum(1), n[idx].sum(1)
    m = S[N > 0] / N[N > 0]
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))
def stats(t):
    if len(t) == 0: return dict(n=0)
    w = t[t.r > 0.05].r; l = t[t.r < -0.05].r
    lo, hi = boot(t)
    return dict(n=len(t), winPct=round(100 * len(w) / len(t), 1), avgWinR=round(w.mean(), 3) if len(w) else None,
                avgLossR=round(l.mean(), 3) if len(l) else None, expR=round(t.r.mean(), 3), sumR=round(t.r.sum(), 1),
                ci95=[round(lo, 3), round(hi, 3)], pnlUsd_fixed1000=round(t.pnl.sum(), 2), tradeDays=int(t.date.nunique()))
def q(dt): d = date.fromisoformat(dt); return f'{d.year}Q{(d.month - 1) // 3 + 1}'
summary = {'window': win, 'from': str(a), 'to': str(b), 'sessions': len(sessions), 'minCoverage': min_cov, 'variants': {}}
for vn in sim.VARIANTS:
    rec = {}
    for c in COSTS:
        t = T[(T.variant == vn) & (T.cost == c)] if len(T) else T
        s = stats(t)
        if len(t):
            t = t.assign(q=t.date.map(q))
            s['byQuarter'] = {k: dict(n=int(len(g)), expR=round(g.r.mean(), 3), sumR=round(g.r.sum(), 2)) for k, g in t.groupby('q')}
            s['bySetupSide'] = {f'{k[0]} {k[1]}': dict(n=int(len(g)), winPct=round(100 * (g.r > 0.05).mean(), 1), expR=round(g.r.mean(), 3)) for k, g in t.groupby(['setup', 'side'])}
            s['byExit'] = {k: dict(n=int(len(g)), expR=round(g.r.mean(), 3)) for k, g in t.groupby('exitReason')}
        rec[f'cost{int(c*1e4)}bp'] = s
    a5, a10 = rec['cost5bp'], rec['cost10bp']
    if a5.get('n'):
        qs = a5['byQuarter']; allq = sorted({q(s_) for s_ in sessions})
        pos = sum(1 for k in allq if qs.get(k, {}).get('expR', 0) > 0)
        checks = {'n>=150': a5['n'] >= 150, 'expR>=+0.20 @0.05%': a5['expR'] >= 0.20, 'CI low>0 @0.05%': a5['ci95'][0] > 0,
                  'expR>0 @0.10%': (a10.get('expR') or -1) > 0, f'positive quarters {pos}/{len(allq)} (most)': pos > len(allq) / 2}
        rec['passBar'] = dict(checks=checks, PASS=all(checks.values()))
    summary['variants'][vn] = rec
summary['simSha256'] = hashlib.sha256(open(os.path.join(os.path.dirname(__file__), 'sim.py'), 'rb').read()).hexdigest()
json.dump(summary, open(f'{RES}/summary_{tag}.json', 'w'), indent=1, default=str)
for vn, rec in summary['variants'].items():
    a5, a10 = rec['cost5bp'], rec['cost10bp']
    print(vn, '| 5bp:', {k: a5.get(k) for k in ('n', 'winPct', 'avgWinR', 'avgLossR', 'expR', 'ci95')}, '| 10bp exp', a10.get('expR'), '| PASS' if rec.get('passBar', {}).get('PASS') else '| fail')
print('days', len(sessions), 'avg watch', round(Dd.watch.mean(), 2), 'avg rvolOk', round(Dd.rvolOk.mean(), 2), 'lowCov excluded', int(Dd.lowCov.sum()))
