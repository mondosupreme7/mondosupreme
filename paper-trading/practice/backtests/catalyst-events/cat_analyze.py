"""Score the catalyst event study. Usage: cat_analyze.py <sip|iex> <dev|both>. Paper only, not advice.
Main bar per PREREGISTRATION-catalyst-2026-12-16.md; walk-forward and neighbor stability (passbar2.py) only with 'both'."""
import sys, os, json
import numpy as np, pandas as pd
from datetime import date
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'round2'))
import passbar2
OUT = os.environ.get('CAT_OUT', '/workspace/catalyst-study/work/results')
SEED = 20261216; REPS = 10000; TEST = ('2025-07-01', '2026-11-30'); SPAN = ('2024-06-03', '2026-11-30')
NONEARN = {'fda_biotech', 'guidance', 'exec_departure'}
V = {  # name: (filter, event selector)
    'V1_gapdown_shorts': ('shorts', lambda t: t.direction == 'down'),
    'V2_vwap_rejection_shorts': ('vwaprej', lambda t: t.direction.notna()),
    'V3_orb': ('orb', lambda t: t.direction.notna()),
    'V4_all_setups': ('all', lambda t: t.direction.notna()),
    'V5_all_setups_earnings': ('all', lambda t: t.catalyst_type == 'earnings'),
    'V6_all_setups_non_earnings': ('all', lambda t: t.catalyst_type.isin(NONEARN)),
}
def q(d): d = date.fromisoformat(d); return f'{d.year}Q{(d.month - 1) // 3 + 1}'
def boot(t, S, rng):
    per = t.groupby('date')['r'].agg(['sum', 'count']).reindex(S, fill_value=0); s, n = per['sum'].values, per['count'].values
    idx = rng.integers(0, len(s), size=(REPS, len(s))); SS, NN = s[idx].sum(1), n[idx].sum(1); m = SS[NN > 0] / NN[NN > 0]
    return [round(float(np.percentile(m, 2.5)), 3), round(float(np.percentile(m, 97.5)), 3)]
def stats(t, S, rng):
    if len(t) == 0: return dict(n=0)
    return dict(n=int(len(t)), expR=round(float(t.r.mean()), 3), sumR=round(float(t.r.sum()), 2), win=round(100 * float((t.r > 0.05).mean()), 1), ci95=boot(t, S, rng))
def pick(T, vn, cost, target='2.0', min_gap=3.0):
    f, selr = V[vn]
    t = T[(T.filt == f) & (T.cost == cost) & (T.target == target)]
    t = t[selr(t) & (t.gap_pct.abs() >= min_gap)]
    return t
def main():
    src, which = sys.argv[1], sys.argv[2]; rng = np.random.default_rng(SEED); W = {}
    for w in (['dev'] if which == 'dev' else ['dev', 'test']):
        T = pd.read_csv(f'{OUT}/trades_{src}_{w}.csv', dtype={'target': str}); T['target'] = T.target.replace({'2': '2.0'})
        S = json.load(open(f'{OUT}/sessions_{src}_{w}.json'))['sessions']; W[w] = (T, S)
    out = {}
    for w, (T, S) in W.items():
        res = {'sessions': len(S), 'variants': {}}
        allq = sorted({q(s) for s in S})
        for vn in V:
            t5, t10 = pick(T, vn, 0.0005), pick(T, vn, 0.001)
            rec = dict(c05=stats(t5, S, rng), c10=stats(t10, S, rng))
            if len(t5):
                bq = t5.assign(qq=t5.date.map(q)).groupby('qq').r.agg(['mean', 'count']); pos = sum(1 for k in allq if k in bq.index and bq.loc[k, 'mean'] > 0)
                rec['quarters'] = {k: [round(float(bq.loc[k, 'mean']), 3), int(bq.loc[k, 'count'])] if k in bq.index else None for k in allq}
                rec['quartersPositive'] = f'{pos}/{len(allq)}'; x = rec['c05']
                rec['mainBar'] = {'n>=150': x['n'] >= 150, 'expR>=+0.20 @0.05%': x['expR'] >= 0.2, 'CI low>0': x['ci95'][0] > 0,
                                  'expR>0 @0.10%': (rec['c10'].get('expR') or -1) > 0, f'quarters positive {pos}/{len(allq)} (most)': pos > len(allq) / 2}
                rec['bySetupSide'] = {f'{a} {b}': stats(g, S, rng) for (a, b), g in t5.groupby(['setup', 'side'])}
                rec['byCatalyst'] = {k: dict(n=int(len(g)), expR=round(float(g.r.mean()), 3)) for k, g in t5.groupby('catalyst_type')}
            res['variants'][vn] = rec
        out[w] = res
    if 'test' in W and src == 'sip':
        T = pd.concat([W['dev'][0], W['test'][0]])
        grid = {'target': ['none', '1.5', '2.0', '2.5'], 'min_gap': [3.0, 4.0, 5.0]}
        for vn in V:
            def run(p, a, b, vn=vn):
                t = pick(T, vn, 0.0005, p['target'], p['min_gap']); return t[(t.date >= a) & (t.date <= b)][['date', 'r']]
            wf = passbar2.walk_forward(run, grid, SPAN[0], SPAN[1]); nb = passbar2.neighbor_stability(run, grid, {'target': '2.0', 'min_gap': 3.0}, TEST[0], TEST[1])
            rec = out['test']['variants'][vn]; rec['walkForward'] = wf; rec['neighbors'] = nb
            rec['VERDICT'] = 'PASS' if rec.get('mainBar') and all(rec['mainBar'].values()) and wf['PASS'] and nb['PASS'] else 'FAIL'
    fn = f'{HERE}/summary_{src}_{which}.json'
    json.dump(out, open(fn, 'w'), indent=1, default=str)
    for w, res in out.items():
        print('==', src, w, 'sessions', res['sessions'])
        for vn, r in res['variants'].items():
            print(vn, r['c05'], '@0.10%', r['c10'].get('expR'), 'q', r.get('quartersPositive'), r.get('VERDICT', ''))
if __name__ == '__main__': main()
