"""Analyze the day-trade gates study (pre-registered in PREREGISTRATION-gates-a/b-2026-12-12.md). Usage: gates_analyze.py <A|B> <dev|both> [out.json].
Primary unit = the unlocked cohort (trades in the variant that are not in the baseline at the same cost). Paper only, not advice."""
import sys, os, json
import numpy as np, pandas as pd
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import passbar2, gates_run
OUT = os.environ.get('GT_OUT', '/workspace/gates-work/results')
SEED = 20261212; REPS = 10000
KEY = ['date', 'symbol', 'side', 'setup', 'entryEt']
TEST = ('2025-07-01', '2026-11-30'); SPAN = ('2024-06-01', '2026-11-30')

def q(d): d = date.fromisoformat(d); return f'{d.year}Q{(d.month - 1) // 3 + 1}'
def boot(t, S, rng):
    per = t.groupby('date')['r'].agg(['sum', 'count']).reindex(S, fill_value=0); s, n = per['sum'].values, per['count'].values
    idx = rng.integers(0, len(s), size=(REPS, len(s))); SS, NN = s[idx].sum(1), n[idx].sum(1); m = SS[NN > 0] / NN[NN > 0]
    return [round(float(np.percentile(m, 2.5)), 3), round(float(np.percentile(m, 97.5)), 3)]
def stats(t, S, rng):
    if len(t) == 0: return dict(n=0)
    return dict(n=int(len(t)), expR=round(float(t.r.mean()), 3), sumR=round(float(t.r.sum()), 2), win=round(100 * float((t.r > 0.05).mean()), 1), ci95=boot(t, S, rng))
def delta(t, base, S, rng):
    a = t.groupby('date')['r'].sum().reindex(S, fill_value=0).values; b = base.groupby('date')['r'].sum().reindex(S, fill_value=0).values
    d = a - b; idx = rng.integers(0, len(d), size=(REPS, len(d))); m = d[idx].mean(1) * len(d)
    return dict(dSumR=round(float(d.sum()), 2), ci95=[round(float(np.percentile(m, 2.5)), 2), round(float(np.percentile(m, 97.5)), 2)])
def sel(T, v, c): return T[(T.variant == v) & (T.cost == c)]
def cohort(T, v, c):
    t, b = sel(T, v, c), sel(T, 'V0_baseline', c)
    kb = set(map(tuple, b[KEY].values)); return t[[tuple(x) not in kb for x in t[KEY].values]]
def displaced(T, v, c):
    t, b = sel(T, v, c), sel(T, 'V0_baseline', c); kt = set(map(tuple, t[KEY].values)); return int(sum(tuple(x) not in kt for x in b[KEY].values))

def load(study, wins):
    W = {}
    for w in wins:
        f = f'{OUT}/trades_{study}_{w}.csv'
        if os.path.exists(f): W[w] = (pd.read_csv(f), sorted(pd.read_csv(f'{OUT}/sessions_{study}_{w}.csv').date))
    return W

def main():
    study, which = sys.argv[1], sys.argv[2]; rng = np.random.default_rng(SEED)
    W = load(study, ['dev'] if which == 'dev' else ['dev', 'test']); out = {}
    for w, (T, S) in W.items():
        res = {'sessions': len(S), 'gates': {}}; base5, base10 = sel(T, 'V0_baseline', 0.0005), sel(T, 'V0_baseline', 0.001)
        res['baseline5'] = stats(base5, S, rng); res['baseline10'] = stats(base10, S, rng)
        for g in gates_run.STUDY[study]:
            L = len(gates_run.GATES[g]); full = f'{g}@L{L}'; rec = {}
            rec['book5'] = stats(sel(T, full, 0.0005), S, rng); rec['deltaVsBaseline5'] = delta(sel(T, full, 0.0005), base5, S, rng)
            rec['displacedBaselineTrades'] = displaced(T, full, 0.0005)
            c5, c10 = cohort(T, full, 0.0005), cohort(T, full, 0.001)
            rec['cohort5'], rec['cohort10'] = stats(c5, S, rng), stats(c10, S, rng)
            rec['levels'] = {f'L{i}': stats(cohort(T, f'{g}@L{i}', 0.0005), S, rng) for i in range(1, L)}
            if len(c5):
                allq = sorted({q(s) for s in S}); bq = c5.assign(q=c5.date.map(q)).groupby('q').r.mean()
                pos = sum(1 for k in allq if bq.get(k, 0) > 0); rec['quartersPositive'] = f'{pos}/{len(allq)}'
                rec['bySetupSide'] = {f'{k[0]} {k[1]}': dict(n=int(len(x)), expR=round(float(x.r.mean()), 3)) for k, x in c5.groupby(['setup', 'side'])}
                rec['gateSupported'] = bool(rec['cohort5']['ci95'][1] < 0)
                rec['mainBar'] = {'n>=150': rec['cohort5']['n'] >= 150, 'expR>=+0.20 @0.05%': rec['cohort5']['expR'] >= 0.2, 'CI low>0': rec['cohort5']['ci95'][0] > 0,
                                  'cohort expR>0 @0.10%': (rec['cohort10'].get('expR') or -1) > 0, f'positive quarters {pos}/{len(allq)} (most)': pos > len(allq) / 2}
            res['gates'][g] = rec
        out[w] = res
    if 'test' in W:   # walk-forward and neighbor stability on the cohort at every level, dev+test span (pass conditions, not tuning)
        T = pd.concat([W['dev'][0], W['test'][0]])
        for g in gates_run.STUDY[study]:
            L = len(gates_run.GATES[g])
            def run(p, a, b, g=g):
                c = cohort(T, f"{g}@L{p['level']}", 0.0005); return c[(c.date >= a) & (c.date <= b)][['date', 'r']]
            grid = {'level': list(range(1, L + 1))}
            wf = passbar2.walk_forward(run, grid, SPAN[0], SPAN[1]); nb = passbar2.neighbor_stability(run, grid, {'level': L}, TEST[0], TEST[1])
            rec = out['test']['gates'][g]; rec['walkForward'] = wf; rec['neighbors'] = nb
            main_ok = all(rec['mainBar'].values()) if 'mainBar' in rec else False
            rec['VERDICT'] = 'PASS' if main_ok and wf['PASS'] and nb['PASS'] else 'FAIL'
    json.dump(out, open(sys.argv[3] if len(sys.argv) > 3 else f'{OUT}/summary_{study}_{which}.json', 'w'), indent=1, default=str)
    for w, res in out.items():
        print('==', w, res['sessions'], 'sessions; baseline', res['baseline5'], '| @0.10%', res['baseline10'].get('expR'))
        for g, r in res['gates'].items():
            print(g, 'cohort', r['cohort5'], '@10', r['cohort10'].get('expR'), 'q', r.get('quartersPositive'), 'displaced', r['displacedBaselineTrades'],
                  '| book', r['book5'].get('n'), r['book5'].get('expR'), 'dSumR', r['deltaVsBaseline5'], '| levels', {k: (v.get('n'), v.get('expR')) for k, v in r['levels'].items()},
                  '| supported', r.get('gateSupported'), '| WF', r.get('walkForward', {}).get('PASS'), 'NB', r.get('neighbors', {}).get('PASS'), r.get('VERDICT', ''))
if __name__ == '__main__': main()
