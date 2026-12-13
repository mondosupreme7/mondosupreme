"""Analyze the ORB-shorts-only study. Usage: orb_analyze.py <iex|sip> <dev|both> [out.json]. Paper only, not advice."""
import sys, os, json
import numpy as np, pandas as pd
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import passbar2
OUT = os.environ.get('OB_OUT', '/workspace/s3-work/results')
SEED = 20261212; REPS = 10000; TEST = ('2025-07-01', '2026-11-30'); SPAN = ('2024-06-01', '2026-11-30')
VS = ['V0_baseline', 'V1_orb_shorts_only', 'V2_orb_shorts_only_no_target', 'V3_orb_shorts_only_cap5']
# grid name (target, cap) -> config name; target in {none, 1.5, 2, 2.5}, cap in {3, 4, 5}
G = {('2', 3): 'V1_orb_shorts_only', ('2', 4): 'N_cap4', ('2', 5): 'V3_orb_shorts_only_cap5',
     ('none', 3): 'V2_orb_shorts_only_no_target', ('none', 4): 'N_notarget_cap4', ('none', 5): 'N_notarget_cap5',
     ('1.5', 3): 'N_target15', ('1.5', 4): 'N_t15_cap4', ('1.5', 5): 'N_t15_cap5',
     ('2.5', 3): 'N_target25', ('2.5', 4): 'N_t25_cap4', ('2.5', 5): 'N_t25_cap5'}
CENTRE = {'V1_orb_shorts_only': ('2', 3), 'V2_orb_shorts_only_no_target': ('none', 3), 'V3_orb_shorts_only_cap5': ('2', 5)}

def q(d): d = date.fromisoformat(d); return f'{d.year}Q{(d.month - 1) // 3 + 1}'
def boot(t, S, rng):
    per = t.groupby('date')['r'].agg(['sum', 'count']).reindex(S, fill_value=0); s, n = per['sum'].values, per['count'].values
    idx = rng.integers(0, len(s), size=(REPS, len(s))); SS, NN = s[idx].sum(1), n[idx].sum(1); m = SS[NN > 0] / NN[NN > 0]
    return [round(float(np.percentile(m, 2.5)), 3), round(float(np.percentile(m, 97.5)), 3)]
def stats(t, S, rng):
    if len(t) == 0: return dict(n=0)
    return dict(n=int(len(t)), expR=round(float(t.r.mean()), 3), sumR=round(float(t.r.sum()), 2), win=round(100 * float((t.r > 0.05).mean()), 1), ci95=boot(t, S, rng))
def sel(T, v, c): return T[(T.variant == v) & (T.cost == c)]

def main():
    src, which = sys.argv[1], sys.argv[2]; rng = np.random.default_rng(SEED); W = {}
    for w in (['dev'] if which == 'dev' else ['dev', 'test']):
        f = f'{OUT}/trades_orb_{src}_{w}.csv'
        if os.path.exists(f): W[w] = (pd.read_csv(f), sorted(pd.read_csv(f'{OUT}/sessions_orb_{src}_{w}.csv').date))
    out = {}
    for w, (T, S) in W.items():
        res = {'sessions': len(S), 'variants': {}}
        b = sel(T, 'V0_baseline', 0.0005); sub = b[(b.setup == 'ORB') & (b.side == 'short')]
        res['baselineOrbShortSubgroup'] = stats(sub, S, rng)
        for vn in VS:
            t5, t10 = sel(T, vn, 0.0005), sel(T, vn, 0.001); rec = dict(book5=stats(t5, S, rng), book10=stats(t10, S, rng))
            if len(t5):
                allq = sorted({q(s) for s in S}); bq = t5.assign(q=t5.date.map(q)).groupby('q').r.mean(); pos = sum(1 for k in allq if bq.get(k, 0) > 0)
                rec['quartersPositive'] = f'{pos}/{len(allq)}'; x = rec['book5']
                rec['mainBar'] = {'n>=150': x['n'] >= 150, 'expR>=+0.20 @0.05%': x['expR'] >= 0.2, 'CI low>0': x['ci95'][0] > 0,
                                  'expR>0 @0.10%': (rec['book10'].get('expR') or -1) > 0, f'positive quarters {pos}/{len(allq)} (most)': pos > len(allq) / 2}
            res['variants'][vn] = rec
        out[w] = res
    if 'test' in W:
        T = pd.concat([W['dev'][0], W['test'][0]])
        def run(p, a, b):
            t = sel(T, G[(p['target'], p['cap'])], 0.0005); return t[(t.date >= a) & (t.date <= b)][['date', 'r']]
        grid = {'target': ['none', '1.5', '2', '2.5'], 'cap': [3, 4, 5]}
        for vn, (tg, cp) in CENTRE.items():
            wf = passbar2.walk_forward(run, grid, SPAN[0], SPAN[1]); nb = passbar2.neighbor_stability(run, grid, {'target': tg, 'cap': cp}, TEST[0], TEST[1])
            rec = out['test']['variants'][vn]; rec['walkForward'] = wf; rec['neighbors'] = nb
            rec['VERDICT'] = 'PASS' if all(rec['mainBar'].values()) and wf['PASS'] and nb['PASS'] else 'FAIL'
    json.dump(out, open(sys.argv[3] if len(sys.argv) > 3 else f'{OUT}/summary_orb_{src}_{which}.json', 'w'), indent=1, default=str)
    for w, res in out.items():
        print('==', src, w, res['sessions'], 'baseline ORB-short subgroup', res['baselineOrbShortSubgroup'])
        for vn, r in res['variants'].items():
            print(vn, r['book5'], '@10', r['book10'].get('expR'), 'q', r.get('quartersPositive'), 'WF', r.get('walkForward', {}).get('PASS'), 'NB', r.get('neighbors', {}).get('PASS'), r.get('VERDICT', ''))
if __name__ == '__main__': main()
