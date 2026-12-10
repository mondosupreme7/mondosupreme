"""Study 4: run each variant exactly ONCE on the test window (2025-07-01..2026-11-30). Marker enforced. Paper only, not advice.
Usage: run_test.py dev|test   (dev = sanity run, no marker)"""
import sys, os, json, hashlib, numpy as np, pandas as pd
from math import erf, sqrt
import s4lib as L, variants as Vr, v6_intraday as V6
win = sys.argv[1]; D = L.STUDY
PREREG = f'{D}/PREREGISTRATION-study4-2026-12-10.md'
assert os.path.exists(PREREG), 'pre-register first'
if win == 'test':
    mk = f'{D}/.test_ran'; assert not os.path.exists(mk), 'test window already run (run-once marker)'
    open(mk, 'w').write('ran')
V3KW = dict(brk=55, exit_n=20, k=3.0, max_pos=10, max_new=3)
KW = {'V3_etf_donchian_trend': V3KW}
COSTS = (0.0005, 0.0010)
res = {}; allt = []
for name in Vr.VARS:
    t5, t10 = [Vr.run(name, win, cs, **KW.get(name, {})) for cs in COSTS]
    res[name] = L.summarize(t5, t10, win); allt += [t5.assign(variant=name, cost=0.0005), t10.assign(variant=name, cost=0.0010)]
name = 'V6_last_half_hour_momentum'
rows = V6.build(win); t5, t10 = [V6.run(win, cs, thr=0.0, stop=0.003, rows=rows) for cs in COSTS]
res[name] = L.summarize(t5, t10, win); allt += [t5.assign(variant=name, cost=0.0005), t10.assign(variant=name, cost=0.0010)]
pd.concat(allt, ignore_index=True).to_csv(f'{D}/trades_study4_{win}.csv', index=False)
sha = lambda f: hashlib.sha256(open(f, 'rb').read()).hexdigest()
meta = dict(window=win, sessions=len(L.sessions_in(win)), preregSha256=sha(PREREG), code={f: sha(f'{D}/{f}') for f in ('s4lib.py', 'variants.py', 'v6_intraday.py', 'run_test.py')})
def nz(x): return 0.5 * (1 + erf(x / sqrt(2)))
fam = []  # (label, expR, ci lo, ci hi) for 18 looks
if win == 'test':
    s1 = json.load(open('/workspace/dt-backtest/results/summary_test_cov85.json'))['variants']
    s2 = json.load(open('/workspace/gap-study/results/summary_gap_test.json'))['variants']
    for k, v in s1.items(): fam.append(('S1 ' + k, v['cost5bp']['expR'], *v['cost5bp']['ci95']))
    for k, v in s2.items(): fam.append(('S2 ' + k, v['cost5bp']['expR'], *v['cost5bp']['ci95']))
    for k, v in res.items():
        if v.get('n5'): fam.append(('S4 ' + k, v['expR5'], *v['ci95_day']))
    F = []
    for lab, e, lo, hi in fam:
        se = (hi - lo) / 3.92; z = e / se; F.append(dict(label=lab, expR=e, ci=[lo, hi], z=round(z, 3), p_one_sided=1 - nz(z)))
    m = len(F); order = sorted(range(m), key=lambda i: F[i]['p_one_sided']); run_max = 0
    for rnk, i in enumerate(order):
        holm = min(1.0, (m - rnk) * F[i]['p_one_sided']); run_max = max(run_max, holm); F[i]['p_holm'] = round(run_max, 4)
        F[i]['p_bonferroni'] = round(min(1.0, m * F[i]['p_one_sided']), 4); F[i]['p_one_sided'] = round(F[i]['p_one_sided'], 5)
    meta['familyOf'] = m; meta['multiplicity'] = F
json.dump(dict(meta=meta, variants=res), open(f'{D}/summary_study4_{win}.json', 'w'), indent=1, default=str)
for vn, r in res.items():
    if not r.get('n5'): print(vn, 'NO TRADES'); continue
    print(f"{vn} | n {r['n5']} | exp5 {r['expR5']:+.3f} | exp10 {r['expR10']:+.3f} | CI {r['ci95_day']} | blockCI {r['ci95_block10']} | Q {r['posQuarters']} | win {r['winPct']}% | hold {r['avgHold']} | {'PASS' if r['PASS'] else 'FAIL'} | >=0.10R {r['reaches_0.10R']}")
if win == 'test':
    for f in meta['multiplicity']: print(f)
