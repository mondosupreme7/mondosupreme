import pandas as pd, re, numpy as np
D=pd.read_csv('split_doc_class.csv',parse_dates=['fdate'])
ev=pd.read_csv('split_events_cik.csv',parse_dates=['date'])
ev=ev[~ev.spinoff].copy(); ev['key']=ev.ticker+'_'+ev.date.dt.strftime('%Y-%m-%d')
MON='(January|February|March|April|May|June|July|August|September|October|November|December)'
def stale(snip,eff):
    s=str(snip)
    # explicit dates Month D, YYYY earlier than eff-120d
    for m in re.finditer(MON+r'\s+\d{1,2},\s+(\d{4})',s):
        try:
            d=pd.Timestamp(f'{m.group(1)} {m.group(0).split()[1].strip(",")} {m.group(2)}')
            if d < eff-pd.Timedelta(days=120): return True
        except: pass
    for m in re.finditer(r'(?i)\bin\s+'+MON+r'\s+(\d{4})',s):
        if int(m.group(2))<eff.year-1 or (int(m.group(2))==eff.year-1 and pd.Timestamp(f'{m.group(1)} 1 {m.group(2)}')<eff-pd.Timedelta(days=150)): return True
    if re.search(r'(?i)previously (announced|declared)|last year',s): return True
    return False
out=[]
for _,e in ev.iterrows():
    g=D[(D.key==e.key)&(D.cls=='ann')].copy()
    g=g[g.fdate<=e.date]
    g['stale']=[stale(s,e.date) for s in g.snip]
    ok=g[~g.stale]
    # prefer 8-K / press release
    if len(ok)==0: ok=ok.assign(form=pd.Series(dtype=str))
    pr=ok[ok.form.str.startswith('8-K')]
    a8=pr.fdate.min() if len(pr) else pd.NaT
    aa=ok.fdate.min() if len(ok) else pd.NaT
    out.append(dict(key=e.key,eff=e.date.date(),ratio=e.flag,ann8k=a8.date() if pd.notna(a8) else None,ann_any=aa.date() if pd.notna(aa) else None,
        forms_any=','.join(sorted(set(ok.form))), n_hits=len(D[D.key==e.key])))
O=pd.DataFrame(out)
O['lag8k']=(pd.to_datetime(O.eff)-pd.to_datetime(O.ann8k)).dt.days
O.to_csv('split_ann_pick.csv',index=False)
pd.set_option('display.width',250); pd.set_option('display.max_rows',300)
print(O.to_string())
