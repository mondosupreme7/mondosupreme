import sys, json, importlib.util
sys.path.insert(0,'/workspace/swing-gate-reopen/work')
from series import load_series
REPO='/workspace/swing-gate-reopen/repo'; sys.path.insert(0, REPO+'/scripts')
spec=importlib.util.spec_from_file_location('scan', REPO+'/scripts/update-oversold-stocks.py'); scan=importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)
series=load_series()
min_bars=int(scan.swing_param('liquidity.minBars',60))
for day in sys.argv[1:]:
    full=[];pref=set()
    for s,S in series.items():
        if s in scan.EXCLUDE or s=='SPY': continue
        i=S.pos.get(day)
        if i is None or i+1<min_bars: continue
        try: row=scan.analyze(s,S.bars(i),s,'NYSE')
        except Exception: continue
        row['flags']=scan.build_flags(row,{}); scan.finalize_swing(row)
        if row.get('swingEligible'): full.append(s)
        if S.cand[i] and S.vr[i]: pref.add(s)
    miss=[s for s in full if s not in pref]
    print(day,'full eligible (no earnings flag)',len(full),'prefilter',len(pref),'missed',miss, flush=True)
