import pandas as pd, numpy as np, json, os, glob
CUT=pd.Timestamp('2015-12-31')
# calendar from SPY
sf=pd.read_parquet('../../survfree-data/prices.parquet',columns=['date','ticker','close','adj_close','volume'],filters=[('date','<=',CUT),('date','>=',pd.Timestamp('2004-01-01'))])
assert sf.date.max()<=CUT
spy=sf[sf.ticker=='SPY'].set_index('date').adj_close.sort_index(); cal=spy.index; Tn=len(cal)
S=spy.values
# survfree labels
iv=pd.read_parquet('../../survfree-data/membership_intervals.parquet')
L=pd.read_csv('label_cik_all.csv')
# price panels: key -> series
px={}
def add(key,df):
    df=df.dropna(subset=['close']).drop_duplicates('date').set_index('date').sort_index()
    px[key]=df
for t,g in sf[sf.ticker!='SPY'].groupby('ticker'):
    add('SF:'+t,g[['date','close','adj_close','volume']])
for f in glob.glob('../data/nt_yahoo/*.json'):
    t=os.path.basename(f)[:-5]
    try: r=json.load(open(f))['chart']['result'][0]
    except Exception: continue
    if 'timestamp' not in r: continue
    q=r['indicators']['quote'][0]
    adj=r['indicators'].get('adjclose',[{}])[0].get('adjclose')
    d=pd.to_datetime(r['timestamp'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
    df=pd.DataFrame({'date':d,'close':q['close'],'volume':q['volume'],'adj_close':adj if adj is not None else q['close']})
    df=df[df.date<=CUT]
    add('Y:'+t,df)
sf_t=set(k[3:] for k in px if k.startswith('SF:'))
T=pd.read_csv('nt_ticker_map.csv')
cik2t=dict(zip(T.cik,T.t)); cik2lab=dict(zip(T.cik,T.lab)); cik2ex=dict(zip(T.cik,T.exchanges.fillna('')))
lab_by_cik=L.groupby('cik').label.apply(list).to_dict()
def keyfor(c):
    for l in lab_by_cik.get(c,[]):
        if 'SF:'+l in px: return 'SF:'+l
    t=cik2t.get(c)
    if isinstance(t,str) and 'Y:'+t in px: return 'Y:'+t
    if isinstance(t,str) and 'SF:'+t in px: return 'SF:'+t
    return None
# events
D=pd.read_csv('nt_all.csv',parse_dates=['date']).sort_values(['cik','date','form'])
D=D.drop_duplicates(['cik','date'])
D['prev']=D.groupby('cik').date.shift(1)
E=D[(D.date>='2005-01-01')&(D.date<=CUT)&D.prev.isna()].copy()
print('first-time dev NT',len(E))
# acceptance times from submissions
def acc_of(c):
    n=f'CIK{c:010d}.json'; out={}
    files=[]
    for d in ['../data/nt_subs','/workspace/wce-hh-1224/data/subs','/workspace/net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub','../data/subs']:
        if os.path.exists(f'{d}/{n}'): files.append(f'{d}/{n}')
        files+=glob.glob(f'{d}/CIK{c:010d}-submissions-*.json')
    for f in files:
        j=json.load(open(f)); r=j['filings']['recent'] if 'filings' in j else j
        for a,fm,ac in zip(r['accessionNumber'],r['form'],r['acceptanceDateTime']):
            if fm in ('NT 10-K','NT 10-Q'): out[a]=ac
    return out
accs={}
rows=[]
for e in E.itertuples():
    if e.cik not in accs: accs[e.cik]=acc_of(e.cik)
    a=accs[e.cik].get(e.acc)
    t0=e.date; shifted=False
    if a:
        et=pd.Timestamp(a).tz_convert('America/New_York') if pd.Timestamp(a).tzinfo else pd.Timestamp(a)
        if et.hour>=16:
            t0=cal[cal.searchsorted(t0,side='right')]; shifted=True
    rows.append(dict(cik=e.cik,form=e.form,fdate=e.date,t0=t0,acc_known=a is not None,shifted=shifted,exch=cik2ex.get(e.cik,'')))
EV=pd.DataFrame(rows)
print('acceptance known',EV.acc_known.mean().round(3),'shifted',EV.shifted.sum())
def idx_on_or_before(dates,d):
    return int(dates.searchsorted(d,side='right'))-1
out=[]
for e in EV.itertuples():
    rec=dict(e._asdict()); rec.pop('Index',None)
    k=keyfor(e.cik); rec['key']=k
    ex=str(e.exch)
    rec['otc']= ('OTC' in ex) and not any(s in ex for s in ['NYSE','Nasdaq'])
    if k is None: rec['status']='no_price'; out.append(rec); continue
    p=px[k]
    # liquidity on last trading day before t0
    h=p[p.index<e.t0].tail(60)
    if len(h)<40: rec['status']='short_history'; out.append(rec); continue
    rec['px']=h.close.iloc[-1]; rec['adv']=(h.close*h.volume).mean()
    if rec['otc']: rec['status']='otc'; out.append(rec); continue
    if np.isnan(rec['adv']):
        # CRSP rows carry no volume: S&P 500 membership stands in for ADV >= $5M
        lab=k[3:]; y=iv[iv.ticker==lab]
        mem=bool(((y.start<=e.t0)&(y.end.isna()|(y.end>e.t0))).any())
        rec['adv_proxy']=mem
        if not (rec['px']>=5 and mem): rec['status']='illiquid'; out.append(rec); continue
    elif not (rec['px']>=5 and rec['adv']>=5e6): rec['status']='illiquid'; out.append(rec); continue
    j0=int(cal.searchsorted(e.t0))
    je=j0+3; jx=je+60
    if je>=Tn: rec['status']='no_entry'; out.append(rec); continue
    if jx>=Tn or cal[jx]>CUT: rec['status']='exit_after_dev'; out.append(rec); continue
    a=p.adj_close.reindex(cal)
    # entry: close on entry day, or next available within 3 days
    ent=None
    for jj in range(je,min(je+4,Tn)):
        if not np.isnan(a.iloc[jj]) and a.iloc[jj]>0: ent=jj; break
    if ent is None: rec['status']='no_entry_price'; out.append(rec); continue
    seg=a.iloc[ent:jx+1]; ok=np.where(seg.notna()&(seg>0))[0]
    exi=ent+ok[-1]
    sr=1-a.iloc[exi]/a.iloc[ent]  # short return = -(exit/entry-1)
    spyr=S[exi]/S[ent]-1
    rec.update(status='ok',entry=cal[ent],exit=cal[exi],je=ent,jx=exi,stock=a.iloc[exi]/a.iloc[ent]-1,short=sr,spy=spyr,exspy=spyr-(a.iloc[exi]/a.iloc[ent]-1),delisted=exi<jx)
    out.append(rec)
R=pd.DataFrame(out)
R.to_csv('nt_events.csv',index=False)
print(R.status.value_counts())
