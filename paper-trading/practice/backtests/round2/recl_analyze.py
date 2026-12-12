"""Analyze the shadow 5-minute VWAP-reclaim study. Usage: recl_analyze.py <iex|sip> <dev|both> [out.json]. Paper only, not advice."""
import sys, os, json
import numpy as np, pandas as pd
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import passbar2
OUT = os.environ.get('RC_OUT', '/workspace/s3-work/results')
SEED = 20261212; REPS = 10000
TEST = ('2025-07-01', '2026-11-30'); SPAN = ('2024-06-01', '2026-11-30')
# variant -> (exit, sides, start-min, neighbour set)
V = {'V1_reclaim_both': ('shadow', ('long', 'short'), 0), 'V2_reclaim_long': ('shadow', ('long',), 0), 'V3_reclaim_short': ('shadow', ('short',), 0),
     'V4_reclaim_from_1030': ('shadow', ('long', 'short'), 630), 'V5_reclaim_live_exit': ('live', ('long', 'short'), 0)}

def q(d): d = date.fromisoformat(d); return f'{d.year}Q{(d.month - 1) // 3 + 1}'
def boot(t, S, rng):
    per = t.groupby('date')['r'].agg(['sum', 'count']).reindex(S, fill_value=0); s, n = per['sum'].values, per['count'].values
    idx = rng.integers(0, len(s), size=(REPS, len(s))); SS, NN = s[idx].sum(1), n[idx].sum(1); m = SS[NN > 0] / NN[NN > 0]
    return [round(float(np.percentile(m, 2.5)), 3), round(float(np.percentile(m, 97.5)), 3)]
def stats(t, S, rng):
    if len(t) == 0: return dict(n=0)
    return dict(n=int(len(t)), expR=round(float(t.r.mean()), 3), sumR=round(float(t.r.sum()), 2), win=round(100 * float((t.r > 0.05).mean()), 1), ci95=boot(t, S, rng))
def pick(T, ex, sides, start, c):
    t = T[(T.exit == ex) & (T.cost == c) & (T.side.isin(sides))]
    return t[t.start >= start] if ex != 'base' else t

def main():
    src, which = sys.argv[1], sys.argv[2]; rng = np.random.default_rng(SEED); W = {}
    for w in (['dev'] if which == 'dev' else ['dev', 'test']):
        f = f'{OUT}/trades_reclaim_{src}_{w}.csv'
        if os.path.exists(f): W[w] = (pd.read_csv(f), sorted(pd.read_csv(f'{OUT}/sessions_reclaim_{src}_{w}.csv').date))
    out = {}
    for w, (T, S) in W.items():
        res = {'sessions': len(S), 'variants': {}}
        res['variants']['V0_baseline'] = {'book5': stats(T[(T.exit == 'base') & (T.cost == 0.0005)], S, rng), 'book10': stats(T[(T.exit == 'base') & (T.cost == 0.001)], S, rng)}
        for vn, (ex, sides, st) in V.items():
            t5, t10 = pick(T, ex, sides, st, 0.0005), pick(T, ex, sides, st, 0.001)
            rec = dict(book5=stats(t5, S, rng), book10=stats(t10, S, rng))
            rec['bySide'] = {k: dict(n=int(len(g)), expR=round(float(g.r.mean()), 3)) for k, g in t5.groupby('side')}
            if len(t5):
                allq = sorted({q(s) for s in S}); bq = t5.assign(q=t5.date.map(q)).groupby('q').r.mean(); pos = sum(1 for k in allq if bq.get(k, 0) > 0)
                rec['quartersPositive'] = f'{pos}/{len(allq)}'; b5 = rec['book5']
                rec['mainBar'] = {'n>=150': b5['n'] >= 150, 'expR>=+0.20 @0.05%': b5['expR'] >= 0.2, 'CI low>0': b5['ci95'][0] > 0,
                                  'expR>0 @0.10%': (rec['book10'].get('expR') or -1) > 0, f'positive quarters {pos}/{len(allq)} (most)': pos > len(allq) / 2}
            res['variants'][vn] = rec
        out[w] = res
    if 'test' in W:
        T = pd.concat([W['dev'][0], W['test'][0]])
        for vn, (ex, sides, st) in V.items():
            def run(p, a, b, sides=sides):
                t = pick(T, p['exit'], sides, p['start'], 0.0005); return t[(t.date >= a) & (t.date <= b)][['date', 'r']]
            grid = {'exit': ['shadow', 'live', 't15'], 'start': [0, 600, 630]}
            centre = {'exit': ex, 'start': st}
            wf = passbar2.walk_forward(run, grid, SPAN[0], SPAN[1]); nb = passbar2.neighbor_stability(run, grid, centre, TEST[0], TEST[1])
            rec = out['test']['variants'][vn]; rec['walkForward'] = wf; rec['neighbors'] = nb
            rec['VERDICT'] = 'PASS' if all(rec['mainBar'].values()) and wf['PASS'] and nb['PASS'] else 'FAIL'
    json.dump(out, open(sys.argv[3] if len(sys.argv) > 3 else f'{OUT}/summary_reclaim_{src}_{which}.json', 'w'), indent=1, default=str)
    for w, res in out.items():
        print('==', src, w, res['sessions'])
        for vn, r in res['variants'].items():
            print(vn, r['book5'], '@10', r['book10'].get('expR'), 'q', r.get('quartersPositive'), r.get('bySide', ''), 'WF', r.get('walkForward', {}).get('PASS'), 'NB', r.get('neighbors', {}).get('PASS'), r.get('VERDICT', ''))
if __name__ == '__main__': main()
