"""Score the ORB both-sides study. Usage: obs_analyze.py <sip|iex> <dev|both>. Paper only, not advice.
Bar and definitions: PREREGISTRATION-orb-both-sides-2026-12-18.md. Walk-forward and neighbor stability only with 'both'."""
import sys, os, json
import numpy as np, pandas as pd
from datetime import date
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'round2'))
import passbar2
OUT = os.environ.get('OBS_OUT', '/workspace/orb-both-sides/work/results')
SEED = 20261218; REPS = 10000; TEST = ('2025-07-01', '2026-11-30'); SPAN = ('2024-06-03', '2026-11-30')
V = ['V0', 'V1', 'V2', 'V3', 'V4', 'V5']
def q(d): d = date.fromisoformat(d); return f'{d.year}Q{(d.month - 1) // 3 + 1}'
def boot(t, S, rng):
    per = t.groupby('date')['r'].agg(['sum', 'count']).reindex(S, fill_value=0); s, n = per['sum'].values, per['count'].values
    idx = rng.integers(0, len(s), size=(REPS, len(s))); SS, NN = s[idx].sum(1), n[idx].sum(1); m = SS[NN > 0] / NN[NN > 0]
    return [round(float(np.percentile(m, 2.5)), 3), round(float(np.percentile(m, 97.5)), 3)]
def stats(t, S, rng):
    if len(t) == 0: return dict(n=0)
    return dict(n=int(len(t)), expR=round(float(t.r.mean()), 3), sumR=round(float(t.r.sum()), 2), win=round(100 * float((t.r > 0.05).mean()), 1), ci95=boot(t, S, rng))
def pick(T, vn, cost, target='2.0', min_gap=3.0):
    t = T[(T.variant == vn) & (T.cost == cost) & (T.target == target)]
    return t[t.gap_pct.abs() >= min_gap]
def diff(tv, tb, S, rng):
    """Paired day-clustered bootstrap of mean R(variant) - mean R(baseline), and of the per-session total-R difference."""
    a = tv.groupby('date')['r'].agg(['sum', 'count']).reindex(S, fill_value=0)
    b = tb.groupby('date')['r'].agg(['sum', 'count']).reindex(S, fill_value=0)
    idx = rng.integers(0, len(S), size=(REPS, len(S)))
    As, An, Bs, Bn = a['sum'].values[idx], a['count'].values[idx], b['sum'].values[idx], b['count'].values[idx]
    ok = (An.sum(1) > 0) & (Bn.sum(1) > 0)
    dm = As.sum(1)[ok] / An.sum(1)[ok] - Bs.sum(1)[ok] / Bn.sum(1)[ok]
    dt_ = (As - Bs).mean(1)
    point = (tv.r.mean() if len(tv) else np.nan) - (tb.r.mean() if len(tb) else np.nan)
    return dict(dExpR=round(float(point), 4), ci95=[round(float(np.percentile(dm, 2.5)), 4), round(float(np.percentile(dm, 97.5)), 4)],
                dSumR=round(float(tv.r.sum() - tb.r.sum()), 2),
                dSumR_per_session_ci95=[round(float(np.percentile(dt_, 2.5)), 4), round(float(np.percentile(dt_, 97.5)), 4)])
def main():
    src, which = sys.argv[1], sys.argv[2]; rng = np.random.default_rng(SEED); W = {}
    for w in (['dev'] if which == 'dev' else ['dev', 'test']):
        T = pd.read_csv(f'{OUT}/trades_{src}_{w}.csv', dtype={'target': str}); T['target'] = T.target.replace({'2': '2.0'})
        C = pd.read_csv(f'{OUT}/cases_{src}_{w}.csv')
        S = json.load(open(f'{OUT}/sessions_{src}_{w}.json'))['sessions']; W[w] = (T, C, S)
    out = {}
    for w, (T, C, S) in W.items():
        res = {'sessions': len(S), 'variants': {}}
        allq = sorted({q(s) for s in S})
        base = pick(T, 'V0', 0.0005)
        okc = C[C.or_ok == True]
        res['bothSidesCases'] = dict(
            tickerDaysSimulated=int(len(C)), orWidthOk=int(len(okc)),
            firstMinBoth_all=int(C.first_min_both.sum()), firstMinBoth_orOk=int(okc.first_min_both.sum()),
            firstBreakBoth_all=int(C.first_break_both.sum()), firstBreakBoth_orOk=int(okc.first_break_both.sum()),
            first5Both_all=int(C.first5_both.sum()), first5Both_orOk=int(okc.first5_both.sum()),
            firstMinBoth_baselineTradedORB=int(((C.first_min_both) & (C.base_setup == 'ORB')).sum()),
            firstBreakBoth_baselineTradedORB=int(((C.first_break_both) & (C.base_setup == 'ORB')).sum()))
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
                kb = set(zip(base.date, base.ticker)); kv = set(zip(t5.date, t5.ticker))
                pass
                mb = base.set_index(['date', 'ticker']); mv = t5.set_index(['date', 'ticker'])
                keys = set(mb.index) | set(mv.index); ch = 0
                for k in keys:
                    a_ = mb.loc[k] if k in mb.index else None; b_ = mv.loc[k] if k in mv.index else None
                    if a_ is None or b_ is None: ch += 1; continue
                    if isinstance(a_, pd.DataFrame) or isinstance(b_, pd.DataFrame): ch += 1; continue
                    if a_.side != b_.side or a_.setup != b_.setup or a_.entry_et != b_.entry_et: ch += 1
                rec['tickerDaysChangedVsV0'] = ch
                if vn != 'V0': rec['diffVsV0'] = diff(t5, base, S, rng)
            res['variants'][vn] = rec
        out[w] = res
    if 'test' in W and src == 'sip':
        T = pd.concat([W['dev'][0], W['test'][0]])
        grid = {'target': ['1.5', '2.0', '2.5'], 'min_gap': [3.0, 4.0]}
        for vn in V:
            def run(p, a, b, vn=vn):
                t = pick(T, vn, 0.0005, p['target'], p['min_gap']); return t[(t.date >= a) & (t.date <= b)][['date', 'r']]
            wf = passbar2.walk_forward(run, grid, SPAN[0], SPAN[1]); nb = passbar2.neighbor_stability(run, grid, {'target': '2.0', 'min_gap': 3.0}, TEST[0], TEST[1])
            rec = out['test']['variants'][vn]; rec['walkForward'] = wf; rec['neighbors'] = nb
            rec['VERDICT'] = 'PASS' if rec.get('mainBar') and all(rec['mainBar'].values()) and wf['PASS'] and nb['PASS'] else 'FAIL'
    fn = f'{HERE}/summary_{src}_{which}.json'
    json.dump(out, open(fn, 'w'), indent=1, default=str)
    for w, res in out.items():
        print('==', src, w, 'sessions', res['sessions'], json.dumps(res['bothSidesCases']))
        for vn, r in res['variants'].items():
            print(vn, r['c05'], '@0.10%', r['c10'].get('expR'), 'q', r.get('quartersPositive'), 'changed', r.get('tickerDaysChangedVsV0'), r.get('diffVsV0', ''), r.get('VERDICT', ''))
if __name__ == '__main__': main()
