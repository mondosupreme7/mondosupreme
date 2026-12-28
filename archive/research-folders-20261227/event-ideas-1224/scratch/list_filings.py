import pandas as pd, json, os
M=pd.read_csv('label_cik_all.csv')
SRC=['../data/subs/','../../wce-hh-1224/data/subs/','../../net-issuance/repo/paper-trading/practice/backtests/net-share-issuance/data/edgar_sub/']
def load(fn):
    for s in SRC:
        if os.path.exists(s+fn): return json.load(open(s+fn))
    return None
rows=[]; nosub=[]
for c in sorted(set(M.cik)):
    d=load(f'CIK{c:010d}.json')
    if d is None: nosub.append(c); continue
    parts=[d['filings']['recent']]
    for x in d['filings'].get('files',[]):
        q=load(x['name'])
        if q is not None: parts.append(q)
    for r in parts:
        for a,fm,fd,rd,at,pd_,sz in zip(r['accessionNumber'],r['form'],r['filingDate'],r['reportDate'],r['acceptanceDateTime'],r['primaryDocument'],r.get('size',[None]*len(r['form']))):
            if fm in ('10-K','10-Q','10-K405','10-KT','10-KSB','10-QSB') and '2002-06-01'<=fd<='2015-12-31':
                rows.append((c,a,fm,fd,rd,at,pd_,sz))
F=pd.DataFrame(rows,columns=['cik','acc','form','fdate','rdate','accept','pdoc','size']).drop_duplicates(['cik','acc'])
print('no submissions',nosub)
print(F.groupby('form').size())
F['yr']=F.fdate.str[:4]
print(F.groupby(['yr','form']).size().unstack().fillna(0).astype(int))
print('size median MB', (F['size'].astype(float)/1e6).groupby(F.form).median().round(2).to_dict(), 'total GB', round(F['size'].astype(float).sum()/1e9,2))
F.to_csv('filings_all.csv',index=False)
