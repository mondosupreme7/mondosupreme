import pandas as pd, numpy as np
C=pd.read_pickle('cf_shares2.pkl')
spl=pd.read_pickle('splits.pkl')
t2c=pd.read_pickle('t2c.pkl')
for t in ['BF-B','BIO','LEN','FOXA','NWSA','CCEP']:
    pass
import json
ct=json.load(open('company_tickers.json'))
for v in ct.values():
    t2c.setdefault(v['ticker'].upper().replace('.','-'), int(v['cik_str']))
p=pd.read_pickle('/workspace/lowvol/data/panel.pkl')
CL=p['CL'].copy(); CL.index=pd.to_datetime(CL.index)
cal=CL.index
H=pd.read_csv('/workspace/stock-trader/dojidad-count/sp500_hist.csv'); H['date']=pd.to_datetime(H.date); H=H.sort_values('date')
Cg={c:g.sort_values('known') for c,g in C.groupby('cik')}
TAGPRI={'EntityCommonStockSharesOutstanding':0,'CommonStockSharesOutstanding':1,'WeightedAverageNumberOfDilutedSharesOutstanding':2}
def factor(t, after, until):
    f=1.0
    for dt,r in spl.get(t,[]):
        if dt>after and dt<=until: f*=r
    return f
def shares_asof(c, t, when):
    g=Cg.get(c)
    if g is None: return None
    x=g[g.known<when]
    if len(x)==0: return None
    # choose observation: latest 'end' date among facts known; tie -> latest known; prefer tag priority
    # restrict to end within 15 months before when
    x=x[x.end>when-pd.Timedelta(days=460)]
    if len(x)==0: return None
    emax=x.end.max()
    y=x[x.end>=emax-pd.Timedelta(days=10)].copy()
    y['pri']=y.tag.map(TAGPRI)
    # prefer the most recent filing's value; for dei multiple classes sum distinct? companyfacts merges classes? assume rows per class -> sum if same accn and tag and end and different values
    best_pri=y.pri.min()
    y=y[y.pri==best_pri]
    accn=y.sort_values('known').accn.iloc[-1]
    y=y[y.accn==accn]
    vals=y.val.round(0).unique()
    v=float(vals.sum()) if len(vals)>1 else float(vals[0])
    end=y.end.max(); known=y.known.max()
    return v, end, known, y.tag.iloc[0]
def ni_asof(t, when):
    c=t2c.get(t)
    if c is None: return None
    a=shares_asof(c,t,when)
    if a is None: return None
    v1,e1,k1,tag1=a
    # prior: observation with end ~ 1 year before e1, known before 'when'
    g=Cg.get(c)
    x=g[(g.known<when)&(g.end<=e1-pd.Timedelta(days=300))&(g.end>=e1-pd.Timedelta(days=430))]
    if len(x)==0: return None
    # closest to e1-365
    target=e1-pd.Timedelta(days=365)
    x=x.assign(dist=(x.end-target).abs())
    e0=x.sort_values(['dist','known']).end.iloc[0]
    y=x[(x.end>=e0-pd.Timedelta(days=10))&(x.end<=e0+pd.Timedelta(days=10))].copy()
    y['pri']=y.tag.map(TAGPRI)
    # prefer same tag as current if available
    if (y.tag==tag1).any(): y=y[y.tag==tag1]
    else: y=y[y.pri==y.pri.min()]
    accn=y.sort_values('known').accn.iloc[-1]
    y=y[y.accn==accn]
    vals=y.val.round(0).unique()
    v0=float(vals.sum()) if len(vals)>1 else float(vals[0])
    e0=y.end.max()
    # split adjust both to 'when' basis
    v1a=v1*factor(t, e1, when); v0a=v0*factor(t, e0, when)
    return dict(ni=np.log(v1a/v0a), v1=v1a, e1=e1, tag=tag1, span=(e1-e0).days)
me=[d for d in pd.Series(cal,index=cal).groupby(cal.to_period('M')).max().values]
me=[pd.Timestamp(d) for d in me if pd.Timestamp('2015-12-01')<=pd.Timestamp(d)<=pd.Timestamp('2026-11-30')]
rows=[]; recs=[]
prev_ex=None; turns=[]
for d in me:
    j=np.searchsorted(H.date.values, np.datetime64(d), side='right')-1
    mem=[t.replace('.','-') for t in H.tickers.iloc[j].split(',')]
    # entry: next session open after d
    k=cal.get_loc(d)+1
    if k>=len(cal): entry_time=d+pd.Timedelta(days=1, hours=9)
    else: entry_time=cal[k]+pd.Timedelta(hours=9, minutes=30)
    nis={}; priced=0
    for t in mem:
        if t in CL.columns and pd.notna(CL.at[d,t]): priced+=1
        r=ni_asof(t, entry_time)
        if r is not None and t in CL.columns and pd.notna(CL.at[d,t]):
            nis[t]=r['ni']; recs.append((d,t,r['ni'],r['tag'],r['span']))
    s=pd.Series(nis)
    n=len(s)
    if n<50: rows.append((d,len(mem),priced,n)); continue
    cut=s.quantile(0.8)
    ex=set(s[s>=cut].index)
    rows.append((d,len(mem),priced,n,len(ex),float((s<0).mean()),float(s.median()),float(cut)))
    if prev_ex is not None:
        pass
R=pd.DataFrame(rows, columns=['date','members','priced','with_ni','excluded','share_ni_neg','median_ni','cut80'])
R['cov_price']=R.priced/R.members; R['cov_ni']=R.with_ni/R.members
R.to_csv('ni_monthly_coverage.csv', index=False)
D=pd.DataFrame(recs, columns=['date','tk','ni','tag','span'])
D.to_pickle('ni_panel.pkl')
R['year']=R.date.dt.year
print(R.groupby('year')[['cov_price','cov_ni','excluded','share_ni_neg']].mean().round(3).to_string())
print('tags', D.tag.value_counts().to_dict())
print('span days', D.span.describe().round(0).to_dict())
