import pandas as pd, numpy as np, json, os, glob
O=pd.read_csv('split_ann_pick.csv',parse_dates=['eff','ann8k','ann_any'])
O['ann']=O.ann8k.fillna(O.ann_any); O['src']=np.where(O.ann8k.notna(),'8-K',np.where(O.ann_any.notna(),'other filing',''))
man={'APC-201908_2006-05-30':'2006-02-07','CB-201601_2006-04-19':'2006-03-15','CI_2007-06-05':'2007-04-25','ETN_2011-03-01':'2011-01-27',
 'JCI-201609_2007-10-03':'2007-07-31','NE-202102_2007-08-29':'2007-07-27','PCAR_2006-08-11':'2006-07-25','SIAL-201511_2007-01-03':'2006-11-16',
 'SUN-201210_2005-08-02':'2005-07-08','TIN-201202_2005-04-04':'2005-02-04','D_2007-11-20':'2007-10-29'}
for k,v in man.items():
    O.loc[O.key==k,'ann']=pd.Timestamp(v); O.loc[O.key==k,'src']='manual EDGAR read'
O.loc[O.ann.isna(),'src']='proxy T0-35cd'
O.loc[O.ann.isna(),'ann']=O.loc[O.ann.isna(),'eff']-pd.Timedelta(days=35)
# acceptance times
r=json.load(open('split_ann_raw.json'))
fix={'APC-201908':773910,'CB-201601':20171,'CI':701221,'ETN':31277,'JCI-201609':53669,'NE-202102':1169055,'SUN-201210':95304,'TIN-201202':731939,'TT':216228,'WFT':32908}
ev=pd.read_csv('split_events_cik.csv'); ev['key']=ev.ticker+'_'+ev.date.astype(str)
cm=ev.set_index('key').cik.to_dict()
def cikof(k):
    t=k.rsplit('_',1)[0]
    if t in fix: return fix[t]
    c=r.get(k,{}).get('cik') or cm.get(k)
    return None if c is None or pd.isna(c) else int(c)
cache={}
def parts(c):
    if c in cache: return cache[c]
    fn=f'CIK{c:010d}.json'; P=[]
    for base in ['../data/subs/','../../wce-hh-1224/data/subs/','../../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/']:
        if os.path.exists(base+fn):
            d=json.load(open(base+fn)); P=[d['filings']['recent']]
            for x in d['filings'].get('files',[]):
                for b2 in ['../data/subs/','../../wce-hh-1224/data/subs/','../../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/']:
                    if os.path.exists(b2+x['name']): P.append(json.load(open(b2+x['name']))); break
            break
    cache[c]=P; return P
accs=[]
for _,e in O.iterrows():
    if e.src=='proxy T0-35cd': accs.append(None); continue
    c=cikof(e.key); times=[]
    fd=str(e.ann.date())
    for p in parts(c) if c else []:
        for a,f,at in zip(p['accessionNumber'],p['filingDate'],p['acceptanceDateTime']):
            if f==fd: times.append(at)
    # earliest acceptance on that filing date
    accs.append(min(times) if times else None)
O['accept_utc']=accs
O['cik']=[cikof(k) for k in O.key]
O['ticker']=O.key.str.rsplit('_',n=1).str[0]
O.to_csv('split_events_final.csv',index=False)
print(O.src.value_counts()); print('no acceptance', O[(O.src!='proxy T0-35cd')&O.accept_utc.isna()][['key','ann','src']].to_string())
