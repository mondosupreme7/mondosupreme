import zipfile, json, collections, pandas as pd, datetime
C=pd.read_pickle('data/cands.pkl')
ciks=set()
for a in C['all']: ciks|=set(a)
z=zipfile.ZipFile('/workspace/prereg-struct-counts/companyfacts.zip')
names=set(z.namelist())
cnt=collections.Counter(); ex=collections.defaultdict(set)
for c in ciks:
    n=f'CIK{int(c):010d}.json'
    if n not in names: continue
    j=json.loads(z.read(n))
    for ns in ('us-gaap','ifrs-full'):
        for tag,v in j.get('facts',{}).get(ns,{}).items():
            if not any(k in tag for k in ['Revenue','Sales','Turnover','IncomeLossFromContinuing']): continue
            for u,xs in v.get('units',{}).items():
                if u!='USD': continue
                for x in xs:
                    if x.get('form') not in ('10-K','10-K/A','20-F','40-F') or not x.get('start'): continue
                    if x['filed']>='2016-01-01': continue
                    days=(datetime.date.fromisoformat(x['end'])-datetime.date.fromisoformat(x['start'])).days
                    if 330<=days<=385:
                        cnt[ns+':'+tag]+=1; ex[ns+':'+tag].add(c)
for t,k in cnt.most_common(80):
    print(k, len(ex[t]), t)
