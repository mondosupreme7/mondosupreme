import pandas as pd, numpy as np, json, os
d=pd.read_pickle('dev_slim.pkl')
for c in d.columns:
    if str(d[c].dtype)=='float32': d[c]=d[c].astype('float64')
d=d.sort_values(['sid','date']).reset_index(drop=True)
g=d.groupby('sid', sort=False)
# pre-event windows ending at prior close: close t-6 to close t-1, and t-11 to t-1
d['pre5']=g.c.shift(1)/g.c.shift(6)-1
d['pre10']=g.c.shift(1)/g.c.shift(11)-1
# eligibility at start of pre window
d['elig_pre5']=g.elig_stock.shift(6)
d['elig_pre10']=g.elig_stock.shift(11)
lastc=pd.read_pickle('series_last.pkl').c

cal=np.sort(d.date.unique())

def load_items(items_wanted):
    p='/workspace/catalyst-gap-dilution/cache/edgar/sub'
    cik2t={}
    rows=[]
    for f in os.listdir(p):
        if '-' in f: continue
        try: dd=json.load(open(os.path.join(p,f)))
        except: continue
        if 'filings' not in dd: continue
        cik2t[int(dd['cik'])]=dd.get('tickers') or []
    for f in os.listdir(p):
        try: dd=json.load(open(os.path.join(p,f)))
        except: continue
        if '-' in f:
            b=dd if 'form' in dd else dd.get('filings',{}).get('recent',{})
            cik=int(f.split('-')[0].replace('CIK',''))
        else:
            if 'filings' not in dd: continue
            b=dd['filings']['recent']; cik=int(dd['cik'])
        if 'form' not in b: continue
        for form,items,fd,acc,accn in zip(b['form'], b['items'], b['filingDate'], b['acceptanceDateTime'], b['accessionNumber']):
            if form!='8-K': continue
            its=set(x.strip() for x in (items or '').split(','))
            for want in items_wanted:
                if want in its:
                    rows.append((cik, want, fd, acc, accn, ','.join(cik2t.get(cik,[]))))
    ev=pd.DataFrame(rows, columns=['cik','item','filingDate','acceptance','accession','tickers']).drop_duplicates(['accession','item'])
    return ev

def reaction_day(ev):
    ev=ev.copy()
    ev['acc']=pd.to_datetime(ev.acceptance, utc=True, errors='coerce').dt.tz_convert('America/New_York')
    ev=ev.dropna(subset=['acc'])
    ev['adate']=ev.acc.dt.tz_localize(None).dt.normalize()
    mins=ev.acc.dt.hour*60+ev.acc.dt.minute
    ev['before']=mins < 9*60+30
    out=[]
    for ad, bef in zip(ev.adate.values, ev.before.values):
        if bef:
            i=np.searchsorted(cal, ad, side='left')
        else:
            i=np.searchsorted(cal, ad, side='right')
        out.append(pd.Timestamp(cal[i]) if i < len(cal) else pd.NaT)
    ev['rday']=out
    ev=ev.explode('sym') if 'sym' in ev.columns else ev
    return ev

def expand(ev):
    ev=ev.copy()
    ev['sym']=ev.tickers.str.split(',')
    ev=ev.explode('sym')
    ev=ev[ev.sym.notna() & (ev.sym!='')]
    return ev

px=d[['sym','date','sid','elig_stock','ret1','mkt','pre5','pre10','elig_pre5','elig_pre10','fwd1','fwd3','fwd5','fwd10','c']].copy()
px=px.sort_values('elig_stock').drop_duplicates(['sym','date'], keep='last')

def summarize(x, col, ctrl_col_frame, label, datecol='date'):
    x=x[x[col].notna()].copy()
    if len(x)==0:
        print(label, 'none'); return
    pool=ctrl_col_frame
    ctrl=pool.groupby('date')[col].mean() if col in pool.columns else None
    ex=x[col]-x[datecol].map(ctrl)
    daily=ex.groupby(x[datecol]).mean()
    t=daily.mean()/(daily.std(ddof=1)/np.sqrt(len(daily))) if len(daily)>2 else np.nan
    yrs=pd.to_datetime(x[datecol]).dt.year
    byy={int(y): round(float(ex[yrs==y].mean()*100),3) for y in sorted(yrs.unique())}
    print(f"{label}: n={len(x)} days={len(daily)} gross={x[col].mean()*100:.3f}% ctrl={x[datecol].map(ctrl).mean()*100:.3f}% excess={ex.mean()*100:.3f}% med={ex.median()*100:.3f}% t={t:.2f} byyear={byy}")

# earnings events
ev=pd.read_pickle('earn_8k_202.pkl')
ev=ev[ev.form=='8-K']
ev=reaction_day(ev)
ev=expand(ev)
ev=ev.dropna(subset=['rday']).drop_duplicates(['sym','rday'])
j=ev.merge(px, left_on=['sym','rday'], right_on=['sym','date'], how='inner')
j=j[(j.rday>='2016-01-01')&(j.rday<='2020-12-31')]
print('earnings joined dev', len(j))

# pre-earnings: eligible at window start, measure pre5/pre10 ending day before reaction
pool=d[(d.date>='2016-01-01')&(d.date<='2020-12-31')]
for col, eligc in [('pre5','elig_pre5'), ('pre10','elig_pre10')]:
    x=j[j[eligc]==True].copy()
    # control: eligible stocks' same pre-window on the reaction date
    base=d[(d[eligc]==True)&(d.date>='2016-01-01')&(d.date<='2020-12-31')]
    summarize(x, col, base, f'PRE earnings all eligible, {col} before reaction day')

# 8-K items
ev2=load_items(['1.01','2.01','7.01','8.01','5.02'])
print('8k item rows', len(ev2), ev2.groupby('item').size().to_dict())
ev2=reaction_day(ev2)
ev2=expand(ev2)
ev2=ev2.dropna(subset=['rday']).drop_duplicates(['item','sym','rday'])
# exclude filings that also contain 2.02 so earnings don't dominate
earn_acc=set(pd.read_pickle('earn_8k_202.pkl').accession)
# can't easily know co-items after filter; skip exclusion if not stored
j2=ev2.merge(px, left_on=['sym','rday'], right_on=['sym','date'], how='inner')
j2=j2[(j2.rday>='2016-01-01')&(j2.rday<='2020-12-31') & (j2.elig_stock==True)]
j2=j2[j2.ret1.abs()<=0.6]
j2['ear']=j2.ret1-j2.mkt
print('8k eligible joined', len(j2), j2.groupby('item').size().to_dict())
base=d[d.elig_stock & (d.date>='2016-01-01') & (d.date<='2020-12-31')]
for item in ['1.01','2.01','7.01','8.01','5.02']:
    sub=j2[j2.item==item].copy()
    if len(sub)<50: 
        print(item, 'too few', len(sub)); continue
    sub['pct']=sub.ear.rank(pct=True)
    for k in [1,5,10]:
        col=f'fwd{k}'
        summarize(sub[sub.pct>=0.8], col, base, f'8K {item} top20% reaction, close +{k}d')
        summarize(sub[sub.pct<=0.2], col, base, f'8K {item} bottom20% reaction long, close +{k}d')
