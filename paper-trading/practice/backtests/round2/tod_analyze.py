"""Analysis for the time-of-day study (pre-registered pass bar). Usage: tod_analyze.py [out.json]. Reads trades_<dev|test>.csv. Paper only."""
import sys, os, json
import numpy as np, pandas as pd
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import passbar2
from tod_sim import GRID, CENTRE
OUT = os.environ.get('TOD_OUT', '/workspace/tod-work'); SEED = 20261213; REPS = 10000
def q(d): d = date.fromisoformat(d); return f'{d.year}Q{(d.month - 1) // 3 + 1}'
def stats(t, S, rng):
    if len(t) == 0: return dict(n=0)
    per = t.groupby('date')['r'].agg(['sum', 'count']).reindex(S, fill_value=0); s, n = per['sum'].values, per['count'].values
    idx = rng.integers(0, len(s), size=(REPS, len(s))); N = n[idx].sum(1); m = s[idx].sum(1)[N > 0] / N[N > 0]
    return dict(n=int(len(t)), win=round(100 * float((t.r > 0.05).mean()), 1), expR=round(float(t.r.mean()), 3), sumR=round(float(t.r.sum()), 1),
                ci95=[round(float(np.percentile(m, 2.5)), 3), round(float(np.percentile(m, 97.5)), 3)])
def sel(T, v, p, slip, etf=None):
    t = T[(T.variant == v) & (np.isclose(T.param, p)) & (np.isclose(T.slip, slip))]
    return t if etf is None else t[t.etf == etf]
def window(T, S, rng):
    res = {}
    allq = sorted({q(s) for s in S})
    for v in GRID:
        c = CENTRE[v]; t5, t10 = sel(T, v, c, 0.0005), sel(T, v, c, 0.001)
        rec = dict(U2_5=stats(t5, S, rng), U2_10=stats(t10, S, rng), U1_5=stats(sel(T, v, c, 0.0005, 1), S, rng), U1_10=stats(sel(T, v, c, 0.001, 1), S, rng))
        if len(t5):
            qq = t5.assign(q=t5.date.map(q)).groupby('q').r.agg(['mean', 'count'])
            rec['byQuarter'] = {k: dict(n=int(r['count']), expR=round(float(r['mean']), 3)) for k, r in qq.iterrows()}
            rec['qPos'] = f"{sum(1 for k in allq if rec['byQuarter'].get(k, {}).get('expR', 0) > 0)}/{len(allq)}"
            rec['bySide'] = {('long' if k > 0 else 'short'): dict(n=int(len(g)), expR=round(float(g.r.mean()), 3)) for k, g in t5.groupby('side')}
            rec['stopExitPct'] = round(100 * float((t5['exit'] == 'stop').mean()), 1)
        nb = []; ps = list(GRID[v][1]); i = ps.index(c)
        for j in (i - 1, i + 1):
            t = sel(T, v, ps[j], 0.0005); nb.append(dict(param=ps[j], n=int(len(t)), expR=round(float(t.r.mean()), 3) if len(t) else None))
        ce = rec['U2_5'].get('expR')
        rec['neighbors'] = nb; rec['neighborPass'] = bool(ce is not None and ce > 0 and all(x['expR'] is not None and x['n'] >= passbar2.NB_MIN_TRADES and x['expR'] > 0 and x['expR'] >= passbar2.NB_MIN_RATIO * ce for x in nb))
        res[v] = rec
    return res
if __name__ == '__main__':
    rng = np.random.default_rng(SEED); out = {}
    W = {}
    for w in ('dev', 'test'):
        f = f'{OUT}/trades_{w}.csv'
        if os.path.exists(f):
            T = pd.read_csv(f); S = sorted(pd.read_csv(f'{OUT}/sessions_{w}.csv').date); W[w] = (T, S); out[w] = dict(sessions=len(S), variants=window(T, S, rng))
            out[w]['dailySource'] = {k: int(v) for k, v in T.drop_duplicates('symbol').dailySrc.value_counts().items()}
    if 'dev' in W and 'test' in W:
        A = pd.concat([W['dev'][0], W['test'][0]]); A = A[np.isclose(A.slip, 0.0005)]
        out['walkForward'] = {}
        for v in GRID:
            run = lambda p, a, b, v=v: A[(A.variant == v) & np.isclose(A.param, p['p']) & (A.date >= a) & (A.date <= b)][['date', 'r']]
            wf = passbar2.walk_forward(run, {'p': list(GRID[v][1])}, '2024-06-01', '2026-11-30'); out['walkForward'][v] = wf
        for v, r in out['test']['variants'].items():
            b5, b10 = r['U2_5'], r['U2_10']
            if not b5.get('n'): r['mainBar'] = dict(PASS=False, checks={'n>=150': False}); continue
            pos = int(r['qPos'].split('/')[0]); tot = int(r['qPos'].split('/')[1]); wf = out['walkForward'][v]
            chk = {'n>=150': b5['n'] >= 150, 'expR>=+0.20 @0.05%': b5['expR'] >= 0.2, 'CI low>0': b5['ci95'][0] > 0, 'expR>0 @0.10%': (b10.get('expR') or -1) > 0,
                   f'quarters {r["qPos"]}': pos > tot / 2, 'walk-forward': wf['PASS'], 'neighbors': r['neighborPass'], 'U1 expR>0': (r['U1_5'].get('expR') or -1) > 0}
            r['mainBar'] = dict(checks=chk, PASS=all(chk.values()))
    json.dump(out, open(sys.argv[1] if len(sys.argv) > 1 else f'{OUT}/summary.json', 'w'), indent=1, default=str)
    for w in ('dev', 'test'):
        if w not in out: continue
        print('==', w, out[w]['sessions'], 'sessions', out[w]['dailySource'])
        for v, r in out[w]['variants'].items():
            print(v, 'U2', r['U2_5'].get('n'), r['U2_5'].get('expR'), r['U2_5'].get('ci95'), '@10', r['U2_10'].get('expR'), 'q', r.get('qPos'), '| U1', r['U1_5'].get('n'), r['U1_5'].get('expR'), '| nb', [(x['param'], x['n'], x['expR']) for x in r['neighbors']], '| side', r.get('bySide'), '| stop%', r.get('stopExitPct'), '|', ('PASS' if r.get('mainBar', {}).get('PASS') else 'fail ' + str([k for k, x in r.get('mainBar', {}).get('checks', {}).items() if not x])) if 'mainBar' in r else '')
    for v, wf in out.get('walkForward', {}).items(): print('WF', v, wf['pooled'], wf['PASS'])
