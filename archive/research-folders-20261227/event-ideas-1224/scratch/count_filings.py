import pandas as pd, numpy as np, json, glob, os, collections
CUT=pd.Timestamp('2015-12-31')
iv=pd.read_parquet('../survfree-data/membership_intervals.parquet')
iv=iv[(iv.end.isna())|(iv.end>'2004-01-01')]
iv=iv[iv.start<=CUT]
print('labels member at some point 2004-2015:',len(iv), iv.ticker.nunique())
m=pd.read_csv('../wce-hh-1224/data/label_cik_map.csv')
mm=iv.merge(m,left_on='ticker',right_on='label',how='left')
print('missing cik', mm.cik.isna().sum(), mm[mm.cik.isna()].ticker.tolist()[:50])
ciks=sorted(set(int(c) for c in mm.cik.dropna()))
print('ciks',len(ciks))
rows=[]
miss=[]
for c in ciks:
    fn=f'CIK{c:010d}.json'
    f='../wce-hh-1224/data/subs/'+fn
    if not os.path.exists(f):
        g=glob.glob('../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/'+f'CIK{c:010d}*.json')
        if not g: miss.append(c); continue
    d=json.load(open(f)) if os.path.exists(f) else None
    parts=[]
    if d is not None:
        parts.append(d['filings']['recent']); extra=[x['name'] for x in d['filings'].get('files',[])]
    else:
        extra=[]
        for gg in g:
            dd=json.load(open(gg))
            parts.append(dd['filings']['recent'] if 'filings' in dd else dd)
    base='../wce-hh-1224/data/subs/' if os.path.exists(f) else '../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/'
    for e in extra:
        if os.path.exists(base+e): parts.append(json.load(open(base+e)))
        else:
            alt=glob.glob('../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/'+e)
            if alt: parts.append(json.load(open(alt[0])))
            else: miss.append((c,e))
    for r in parts:
        for a,fm,fd,rd,acc,pd_ in zip(r['accessionNumber'],r['form'],r['filingDate'],r['reportDate'],r['acceptanceDateTime'],r['primaryDocument']):
            if fm in ('10-K','10-Q','NT 10-K','NT 10-Q','10-K405','10-KSB','10-QSB') and '2003'<=fd<='2015-12-31':
                rows.append((c,a,fm,fd,rd,acc,pd_))
F=pd.DataFrame(rows,columns=['cik','acc','form','fdate','rdate','accept','pdoc']).drop_duplicates(['cik','acc'])
print('missing',miss[:20],len(miss))
print(F.groupby('form').size())
F['yr']=F.fdate.str[:4]
print(F[F.form.isin(['10-K','10-Q'])].groupby(['yr','form']).size().unstack())
print(F[F.form.str.startswith('NT')].groupby(['yr','form']).size().unstack())
F.to_csv('scratch/filings_members.csv',index=False)
